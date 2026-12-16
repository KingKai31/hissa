"""Notice-text guard: a notice may never state a heir's share (percent, fraction, or the word for it).
Pure function; used by the notice schema in main.py. Mirrors packets' fraction rule at the notice layer."""
import re
import unicodedata

_DIGIT = lambda s: "".join(str(unicodedata.digit(c)) if unicodedata.category(c) == "Nd" else c for c in s)  # noqa: E731
_FRACTION = re.compile(r"\d+\s*[/⁄∕÷]\s*\d+|\d\s*(?:in|out of|of)\s*\d|[%％٪]|[¼-¾⅐-⅞↉]")
_LAND_RECORD = re.compile(r"(?<![\d/])7\s*/\s*12(?![\d/])")  # '7/12' extract is a document name, not a share
_WORDS = re.compile(
    r"\bshares?\b|\bhalf\b|\bquarter\b|\bthird\b|\bpercent\w*\b|\bper cent\b|\bportion\b|हिस्स\w*|वाटा|वाट्य\w*|निम्मा|"
    r"अर्ध\w*|आधा|आधे|तिहाई|चतुर्थांश|ಪಾಲು|ಹಿಸ್ಸಾ|ಅರ್ಧ|ಮೂರನೇ\s*ಒಂದು|ಶೇಕಡಾ|प्रतिशत|टक्के\w*",
    re.I,
)


def states_fraction(text: str) -> bool:
    t = unicodedata.normalize("NFKC", _DIGIT(text))
    t = "".join(c for c in t if unicodedata.category(c) != "Cf")
    return bool(_FRACTION.search(_LAND_RECORD.sub("", t)) or _WORDS.search(t))


def reject_fraction_text(text: str | None) -> str | None:
    if text is not None and states_fraction(text):
        raise ValueError("notice must not contain fractions or percentages")
    return text
