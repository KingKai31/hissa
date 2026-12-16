"""Shared text helpers. Document text is untrusted data: we only extract fields, never interpret it.

Tolerant extraction: invisible/bidi stripping, digit normalisation (any Unicode decimal digit), label anchors
with optional separator (':', '-', '=', or just whitespace), fuzzy label matching for OCR typos, column-bleed
splitting, label-on-one-line / value-on-next-line, and per-field validators."""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal

from rapidfuzz import fuzz

from . import guard

_SEP_CLASS = r"[:：=\-–—|]"
_OCR_DIGIT = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "|": "1"})


def norm_digits(s: str) -> str:
    """Map every Unicode decimal digit (Devanagari, Kannada, Arabic-Indic, fullwidth ...) to ASCII."""
    return "".join(str(unicodedata.digit(c)) if unicodedata.category(c) == "Nd" else c for c in s)


def ocr_digits(s: str) -> str:
    """OCR confusions inside a value that must be numeric (O->0, l/I->1)."""
    return norm_digits(s).translate(_OCR_DIGIT)


def clean_text(text: str) -> str:
    t = guard.strip_invisible(text)
    t = t.replace(" ", " ").replace("\r\n", "\n").replace("\r", "\n")
    return norm_digits(t)


def flag_injection(text: str, issues: list[str]) -> None:
    tags = guard.detect(text)
    if tags:
        issues.append("suspicious_instruction_text_ignored")
        issues.append("injection_layers:" + ",".join(tags))
    if guard.has_hidden_chars(text):
        issues.append("hidden_unicode_stripped")


def _sep_re(p: str) -> re.Pattern:
    return re.compile(rf"^(?:{p})\s*(?:{_SEP_CLASS}\s*|\s+|$)(.*)$", re.I)


_COMPILED: dict[int, list[tuple[str, re.Pattern]]] = {}


def _compiled(table: dict[str, list[str]]) -> list[tuple[str, re.Pattern]]:
    k = id(table)
    if k not in _COMPILED:
        _COMPILED[k] = [(key, _sep_re(p)) for key, pats in table.items() for p in pats]
    return _COMPILED[k]


def match_label(line: str, table: dict[str, list[str]], canon: dict[str, list[str]] | None = None
                ) -> tuple[str, str] | None:
    line = line.strip().lstrip("*•·-–— \t")
    if not line:
        return None
    best: tuple[int, str, str] | None = None  # longest label wins so 'Owner Name' beats 'Owner'
    for key, rx in _compiled(table):
        m = rx.match(line)
        if m:
            consumed = len(line) - len(m.group(1))
            if best is None or consumed > best[0]:
                best = (consumed, key, m.group(1).strip())
    if best:
        return best[1], best[2]
    return _fuzzy_label(line, canon) if canon else None


def _norm_label(s: str) -> str:
    return re.sub(r"[\s.\-_]+", "", s.casefold())


def _fuzzy_label(line: str, canon: dict[str, list[str]]) -> tuple[str, str] | None:
    m = re.match(rf"^([^:：=\-–—|]{{2,32}}?)\s*{_SEP_CLASS}\s*(.*)$", line)
    cands: list[tuple[str, str]] = []
    if m:
        cands.append((m.group(1), m.group(2)))
    words = line.split()
    for n in (1, 2, 3):
        if len(words) > n:
            cands.append((" ".join(words[:n]), " ".join(words[n:])))
    best: tuple[float, str, str] | None = None
    for head, val in cands:
        h = _norm_label(head)
        if len(h) < 3:
            continue
        for key, names in canon.items():
            for nm in names:
                c = _norm_label(nm)
                score = fuzz.ratio(h, c)
                need = 92 if len(c) <= 4 else 84
                if score >= need and (best is None or score > best[0]):
                    best = (score, key, val.strip())
    return (best[1], best[2]) if best else None


def _segments(line: str, table: dict[str, list[str]], canon) -> list[str]:
    """Split column bleed ('District: Pune    Taluka: Haveli') when at least two segments start with a label."""
    parts = [p for p in re.split(r"\t+|\s{3,}|\s\|\s", line.strip()) if p.strip()]
    if len(parts) > 1 and sum(match_label(p, table, canon) is not None for p in parts) >= 2:
        return parts
    return [line]


def collect(text: str, table: dict[str, list[str]], canon: dict[str, list[str]] | None = None,
            numeric: frozenset[str] = frozenset()) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    last: str | None = None  # previous labelled key, for value-on-next-line / wrapped numbers
    for raw in clean_text(text).splitlines():
        if not raw.strip():
            continue
        for seg in _segments(raw, table, canon):
            r = match_label(seg, table, canon)
            if r:
                k, v = r
                out.setdefault(k, []).append(v)
                last = k
                continue
            s = seg.strip()
            if last is not None and out.get(last):
                if out[last][-1] == "" and not re.match(r"^\W*$", s):
                    out[last][-1] = s
                    continue
                if last in numeric and re.fullmatch(r"[\d\s\-.]+", s):
                    out[last][-1] += " " + s
                    continue
            last = None
    return {k: [x for x in v if x] for k, v in out.items() if any(v)}


def ocr_digits_if_numeric(v: str) -> str:
    """O->0 / l->1 repairs only when the token is otherwise numeric ('4O' -> '40'); '2A' is untouched."""
    s = norm_digits(v)
    fixed = s.translate(_OCR_DIGIT)
    return fixed if re.fullmatch(r"[\d/.\- ]+", fixed.strip()) else s


def clean_id(v: str) -> str | None:
    v = re.sub(r"\s+", "", ocr_digits_if_numeric(v)).strip(".,;:")
    return v or None


_IDCH = r"[0-9A-Za-zऀ-ॿಀ-೿]+"


def valid_id(v: str | None, issues: list[str], field: str) -> str | None:
    """Survey / hissa / khata ids: alphanumeric, '/' or '-' sub-parts."""
    if v is None:
        return None
    if not re.fullmatch(rf"{_IDCH}(?:[/\-]{_IDCH})*", v):
        issues.append(f"{field}_invalid")
        return None
    return v


def valid_name(v: str | None) -> str | None:
    """Place/person names must contain a letter; stray label punctuation is trimmed."""
    if not v:
        return None
    v = re.sub(r"\s+", " ", v).strip(" .,;:-–—|")
    return v if any(unicodedata.category(c).startswith("L") for c in v) else None


def valid_names(vals: list[str]) -> list[str]:
    return [n for n in (valid_name(v) for v in vals) if n]


def parse_verification_no(vals: list[str] | None, issues: list[str]) -> str | None:
    if not vals:
        return None
    digits = re.sub(r"\D", "", ocr_digits(vals[0]))
    if len(digits) != 16:
        issues.append("verification_no_not_16_digits")
        return None
    return digits


def q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.0001"))
