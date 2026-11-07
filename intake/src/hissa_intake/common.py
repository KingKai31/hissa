"""Shared text helpers. Document text is untrusted data: we only regex-extract, never interpret."""
from __future__ import annotations

import re
from decimal import Decimal

_DIGITS = {}
for base in (0x0966, 0x0CE6):  # Devanagari, Kannada digits
    for i in range(10):
        _DIGITS[base + i] = ord("0") + i

_INJECTION = re.compile(
    r"ignore (all |any )?(previous|prior|above)|system prompt|you are (now )?an? (ai|assistant)|disregard .{0,30}instruction",
    re.I,
)


def norm_digits(s: str) -> str:
    return s.translate(_DIGITS)


def flag_injection(text: str, issues: list[str]) -> None:
    if _INJECTION.search(text):
        issues.append("suspicious_instruction_text_ignored")


def match_label(line: str, table: dict[str, list[str]]) -> tuple[str, str] | None:
    line = line.strip()
    for key, pats in table.items():
        for p in pats:
            m = re.match(rf"^(?:{p})\s*[:：]\s*(.+)$", line, re.I)
            if m:
                return key, m.group(1).strip()
    return None


def collect(text: str, table: dict[str, list[str]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in norm_digits(text).splitlines():
        r = match_label(line, table)
        if r:
            out.setdefault(r[0], []).append(r[1])
    return out


def clean_id(v: str) -> str:
    return re.sub(r"\s+", "", v).strip(".,;")


def parse_verification_no(vals: list[str] | None, issues: list[str]) -> str | None:
    if not vals:
        return None
    digits = re.sub(r"\D", "", vals[0])
    if len(digits) != 16:
        issues.append("verification_no_not_16_digits")
        return None
    return digits


def q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.0001"))
