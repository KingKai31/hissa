from __future__ import annotations

import re
import unicodedata

from indic_transliteration import sanscript
from pydantic import BaseModel
from rapidfuzz import fuzz

_HONORIFICS = {"shri", "shree", "sri", "smt", "shrimati", "kumari", "kum", "late", "mr", "mrs", "ms", "sau", "श्री", "श्रीमती", "सौ", "कै", "ಶ್ರೀ", "ಶ್ರೀಮತಿ"}


class NameMatch(BaseModel):
    score: float  # 0-100
    reason: str
    auto_merge: bool = False  # always False: rules engine / human decides


def _script(s: str) -> str | None:
    for ch in s:
        o = ord(ch)
        if 0x0900 <= o <= 0x097F:
            return sanscript.DEVANAGARI
        if 0x0C80 <= o <= 0x0CFF:
            return sanscript.KANNADA
    return None


def _to_latin(s: str) -> str:
    sc = _script(s)
    return sanscript.transliterate(s, sc, sanscript.ITRANS) if sc else s


def phonetic_key(name: str) -> str:
    s = unicodedata.normalize("NFC", name).strip()
    s = " ".join(w for w in re.split(r"[\s.,]+", s) if w and w.lower() not in _HONORIFICS)
    s = _to_latin(s)
    # case-significant ITRANS -> loose phonetics
    s = re.sub(r"shh|Sh|sh|S", "s", s)
    s = re.sub(r"Ch|ch", "c", s)
    s = re.sub(r"\.n|\.N|M|~n|N|n", "n", s)
    s = s.lower().replace("w", "v").replace("z", "j").replace("x", "ks")
    s = re.sub(r"[^a-z ]", "", s)
    s = s.replace("h", "")  # aspirates / visarga
    s = re.sub(r"([aeiou])\1+", r"\1", s)  # long vowels
    s = s.replace("a", "")  # schwa / short-a variance (Ramchandra ~ Ramachandra)
    s = re.sub(r"(.)\1+", r"\1", s)  # double consonants
    return " ".join(sorted(s.split()))


def match_names(a: str, b: str) -> NameMatch:
    ka, kb = phonetic_key(a), phonetic_key(b)
    if not ka or not kb:
        return NameMatch(score=0.0, reason="empty_name")
    score = round(max(fuzz.ratio(ka, kb), fuzz.token_sort_ratio(ka, kb)), 1)
    if score == 100:
        reason = f"phonetic_keys_identical:{ka}"
    elif score >= 85:
        reason = f"phonetic_keys_close:{ka}~{kb}"
    else:
        reason = f"phonetic_keys_differ:{ka}!~{kb}"
    return NameMatch(score=score, reason=reason)
