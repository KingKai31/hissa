"""Script-independent name matching via a consonant skeleton (Latin, Devanagari, Kannada)."""
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

# Devanagari consonants U+0915..U+0939 ('_' = dropped). Kannada has the same layout at +0x380.
_IND = "kkggn" "ccjjn" "ttddn" "ttddn" "n" "ppbbm" "_" "rr" "lll" "v" "sss" "_"
FUZZY = 0.8


def _collapse(s: str) -> str:
    return re.sub(r"(.)\1+", r"\1", s)


def _indic(tok: str) -> str:
    out = []
    for ch in tok:
        o = ord(ch)
        if 0x0C80 <= o <= 0x0CFF:
            o -= 0x380
        if 0x0915 <= o <= 0x0939:
            out.append(_IND[o - 0x0915])
        elif o == 0x0943:  # vocalic r
            out.append("r")
    return _collapse("".join(out).replace("_", ""))


def _latin(tok: str) -> str:
    s = tok.lower().replace("ow", "o").replace("ch", "C").replace("c", "k")
    s = re.sub(r"[nm](?=[bCdfgjklmnpqrstvwxz])", "", s)  # nasal before consonant (anusvara)
    s = s.replace("w", "v").replace("z", "j").replace("q", "k").replace("x", "ks").replace("C", "c")
    s = re.sub(r"[^a-z]", "", s)
    return _collapse(re.sub(r"[aeiouyh]", "", s))


def skeleton(token: str) -> str:
    return _indic(token) if any(ord(c) > 0x900 for c in token) else _latin(token)


def parse(name: str) -> tuple[list[str], list[str]]:
    """-> (skeletons of full tokens, skeletons of initials)."""
    full, inits = [], []
    for raw in re.split(r"[\s.,]+", name.strip()):
        if not raw:
            continue
        sk = skeleton(raw)
        if len(raw) == 1 and raw.isascii() and raw.isalpha():
            inits.append("*" if raw.lower() in "aeiouc" or not sk else sk[0])  # '*' = wildcard (vowel / c-ch / k-c)
        elif sk:
            full.append(sk)
    return full, inits


@dataclass(frozen=True)
class NameMatch:
    score: float
    kind: str  # exact | initials | fuzzy | none

    @property
    def same(self) -> bool:  # same spelling up to script/vowels/initials
        return self.kind in ("exact", "initials")

    @property
    def likely(self) -> bool:  # same person, possibly a spelling variant
        return self.kind != "none"


def _subseq(short: list[str], long: list[str]) -> list[str] | None:
    """Leftover tokens of `long` if `short` is an in-order subsequence of it, else None."""
    rest, i = [], 0
    for t in long:
        if i < len(short) and t == short[i]:
            i += 1
        else:
            rest.append(t)
    return rest if i == len(short) else None


def match(a: str, b: str) -> NameMatch:
    fa, ia = parse(a)
    fb, ib = parse(b)
    if not fa or not fb:
        return NameMatch(0.0, "none")
    if fa == fb:
        return NameMatch(1.0, "exact") if ia == ib else NameMatch(0.97, "initials")
    for (xf, xi), (yf, yi) in (((fa, ia), (fb, ib)), ((fb, ib), (fa, ia))):
        if xi and not yi:
            rest = _subseq(xf, yf)
            if rest is not None and len(rest) == len(xi):
                firsts = [t[0] for t in rest]
                ok = True
                for i in (i for i in xi if i != "*"):
                    if i in firsts:
                        firsts.remove(i)
                    else:
                        ok = False
                if ok:
                    return NameMatch(0.97, "initials")
    for short, long in ((fa, fb), (fb, fa)):
        if len(short) < len(long) and _subseq(short, long) is not None:
            return NameMatch(0.85, "fuzzy")  # a token dropped (e.g. father's name omitted)
    if len(fa) == len(fb):
        score = min(SequenceMatcher(None, x, y).ratio() for x, y in zip(fa, fb))
    else:
        score = SequenceMatcher(None, " ".join(fa), " ".join(fb)).ratio()
    return NameMatch(score, "fuzzy" if score >= FUZZY else "none")


def best(name: str, pool: list[str]) -> tuple[NameMatch, str | None]:
    top, who = NameMatch(0.0, "none"), None
    for p in pool:
        m = match(name, p)
        if m.score > top.score:
            top, who = m, p
    return top, who
