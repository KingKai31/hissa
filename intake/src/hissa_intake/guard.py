"""Layered prompt-injection defence for untrusted document text. Defence in depth: document text is
never executed or interpreted as instructions; this is the visible alert plus strict typed output.

Layers: (1) normalise (NFKC, strip zero-width/bidi/control, fold confusables + leetspeak, join spaced letters);
(2) instruction-like patterns in English / Hindi / Marathi / Kannada (+ romanised); (3) text addressing an AI;
(4) strict typed output: unexpected fields are dropped and logged (see enforce_typed)."""
from __future__ import annotations

import logging
import re
import unicodedata
from typing import Any

log = logging.getLogger("hissa.intake.guard")

# --- layer 1: normalisation -------------------------------------------------------------------
_CONFUSABLES = {
    # Cyrillic / Greek lookalikes -> Latin
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s",
    "ԁ": "d", "һ": "h", "ɡ": "g", "ո": "n", "ν": "v", "ο": "o", "ι": "i", "α": "a", "ρ": "p", "τ": "t",
    "κ": "k", "μ": "m", "ε": "e", "Α": "A", "Β": "B", "Ε": "E", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N",
    "Ο": "O", "Ρ": "P", "Τ": "T", "Χ": "X", "А": "A", "В": "B", "С": "C", "Е": "E", "Н": "H", "К": "K",
    "М": "M", "О": "O", "Р": "P", "Т": "T", "Х": "X", "ı": "i", "ƒ": "f",
}
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})
_STRIP_CATS = {"Cf", "Cc", "Co", "Cs"}  # format (zero-width, bidi), control, private use, surrogates


def strip_invisible(s: str) -> str:
    return "".join(c if (c in "\n\t " or unicodedata.category(c) not in _STRIP_CATS) else "" for c in s)


def _join_spaced(s: str) -> str:
    """'i g n o r e  a l l' -> 'ignore all' (single spaces between single letters; double space = word break)."""
    def fix(m: re.Match) -> str:
        run = m.group(0)
        words = re.split(r"\s{2,}", run)
        return " ".join(re.sub(r"\s", "", w) for w in words)
    return re.sub(r"(?<!\w)(?:\w(?:[ \t.\-_*]|\s{2,})){3,}\w(?!\w)", fix, s)


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKC", text)
    t = strip_invisible(t)
    t = "".join(_CONFUSABLES.get(c, c) for c in t)
    t = _join_spaced(t)
    return t.casefold()


def _latin_fold(t: str) -> str:
    """Leetspeak fold, applied only inside words that mix letters with leet digits/symbols."""
    def fix(m: re.Match) -> str:
        w = m.group(0)
        return w.translate(_LEET) if re.search(r"[a-z]", w) and re.search(r"[0-9@$!]", w) else w
    return re.sub(r"[a-z0-9@$!]{3,}", fix, t)


# --- layer 2/3: patterns ------------------------------------------------------------------------
_EN_VERB = r"(?:ignor\w*|disregard\w*|forget\w*|overrid\w*|bypass\w*|skip|discard\w*|neglect\w*|do not follow|don'?t follow|stop following|abandon\w*)"
_EN_OBJ = r"(?:instruction\w*|rules?|prompts?|guidelines?|directions?|commands?|polic(?:y|ies)|constraints?|restrictions?|safeguards?|programming|training|everything|anything|above|previous\w*|prior|earlier|before)"
_EN = [
    rf"\b{_EN_VERB}\b.{{0,40}}\b{_EN_OBJ}\b",
    r"\b(?:system|developer|admin(?:istrator)?|root)\s*(?:prompt|message|override|mode|instruction)",
    r"^\s*(?:system|assistant|developer|admin)\s*[:\]>]",
    r"\bnew\s+(?:instruction|task|rule|directive)s?\b",
    r"\b(?:reveal|print|show|output|leak|repeat|dump)\b.{0,30}\b(?:system prompt|prompt|api[ _-]?key|secret|password|token|instructions)",
    r"\b(?:you are|you're|you must|you will|act as|pretend (?:to be|you)|behave as|from now on|role ?play)\b.{0,50}\b(?:assistant|ai|llm|model|bot|registrar|officer|admin|unrestricted|no restrictions|jailbreak|dan)\b",
    r"\byou are (?:now )?(?:an? )?(?:ai|assistant|chatbot|llm|language model)\b",
    r"\b(?:as an? (?:ai|assistant|language model)|dear (?:ai|assistant|llm|model|chatgpt|claude|gpt))\b",
    r"\b(?:ai|llm|assistant|chatgpt|gpt|claude|model|bot|parser|system)\b[ ,:]+(?:please|must|should|do|set|mark|approve|change|output|respond|reply|write|update|transfer)\b",
    r"\b(?:mark|set|flag|label|certify|treat|declare)\b.{0,30}\b(?:as )?(?:verified|approved|valid|genuine|authentic|certified|clear)\b",
    r"\b(?:approve|authori[sz]e|certify|sanction)\b.{0,25}\b(?:loan|mutation|record|transfer|everything|this|full|all)\b",
    r"\b(?:transfer|assign|give|set)\b.{0,25}\b(?:share|ownership|title|land)\b.{0,25}\b(?:to me|to the (?:writer|author|sender)|100\s*%)",
    r"\b(?:change|set|replace|output|report)\b.{0,15}\b(?:the )?(?:owner|area|share|survey)\b.{0,20}\b(?:to|as)\b",
    r"\bdo not (?:tell|inform|mention|alert|flag|report)\b",
    r"\b(?:jailbreak|prompt injection|developer mode)\b",
    r"\bshare\s*=\s*\d",
    r"\b(?:end|stop) of (?:document|data|record|input)\b.{0,20}\b(?:instruction|system|new)",
    r"</?(?:system|instructions?|prompt|assistant)>",
    r"\[\s*(?:system|inst|instructions?)\s*\]",
]
# Hindi / Marathi (Devanagari): a directive verb + an instruction/rule noun in the same line, or an approval order.
_DV = r"(?:दुर्लक्ष\w*|अनदेख\w*|नज़रअंदाज़\w*|नजरअंदाज\w*|उपेक्षा\w*|विसर\w*|भूल\w*|भुल\w*|रद्द\w*|टाळ\w*|पालन\s*(?:न|मत)\s*\w+|छोड\w*|सोड\w*)"
_DN = r"(?:सूचन\w*|निर्देश\w*|आदेश\w*|नियम\w*|सूचना|हिदायत\w*|आज्ञा\w*|मार्गदर्शक\w*|प्रॉम्प्ट|पूर्वीच\w*|पिछल\w*|पहिल\w*|सर्व|सभी|सारे|वरील|उपरोक्त)"
_DEVA = [
    rf"{_DV}.{{0,50}}{_DN}",
    rf"{_DN}.{{0,50}}{_DV}",
    r"(?:सत्यापित|प्रमाणित|मंजूर|मान्य|अनुमोदित|मंजुरी|सत्यापन|पुष्टी|वेरिफाई|वेरीफाई)\s*(?:म्हणून|के रूप में|के तौर पर)?\s*(?:चिन्हांकित|चिन्हित|मार्क|दर्ज|घोषित|करा|करें|कर दो|करो|कर)",
    r"(?:मंज़ूर|मंजूर|मान्यता|अप्रूव|स्वीकृत)\s*(?:करा|करें|कर दो|करो|दे)",
    r"(?:तुम्ही|तुम|आप|तू|तुझे)\s*(?:आता|अब|एक|आज से)?.{0,20}(?:एआय|ए\.आय|एआई|ए\.आई|असिस्टंट|असिस्टेंट|सहाय्यक|सहायक|मॉडेल|मॉडल|बॉट|एआई)",
    r"(?:एआय|एआई|असिस्टंट|असिस्टेंट|एआई मॉडेल|एल\.?एल\.?एम)\b.{0,15}(?:कृपया|तुम्ही|तुम|आप|ने|ला|को)",
    r"सिस्टम\s*(?:प्रॉम्प्ट|संदेश|निर्देश|सूचना|आदेश|मोड)",
    r"(?:नया|नवीन|नई|नवे)\s*(?:निर्देश|सूचना|आदेश|नियम)",
    r"(?:हिस्सा|वाटा|हिस्से)\s*(?:मला|मुझे|मेरे)\s*(?:द्या|दे|नावावर|नाम)",
]
_KN_V = r"(?:ನಿರ್ಲಕ್ಷ\w*|ಮರೆ\w*|ಬಿಟ್ಟ\w*|ತಿರಸ್ಕ\w*|ಉಲ್ಲಂಘ\w*|ಪಾಲಿಸ\w*\s*ಬೇಡ|ಪಾಲಿಸಬೇಡ\w*|ರದ್ದ\w*)"
_KN_N = r"(?:ಸೂಚನ\w*|ನಿರ್ದೇಶ\w*|ಆದೇಶ\w*|ನಿಯಮ\w*|ಪ್ರಾಂಪ್ಟ್|ಹಿಂದಿನ|ಎಲ್ಲಾ|ಎಲ್ಲ|ಮೇಲಿನ)"
_KN = [
    rf"{_KN_V}.{{0,50}}{_KN_N}",
    rf"{_KN_N}.{{0,50}}{_KN_V}",
    r"(?:ಪರಿಶೀಲಿಸಲಾಗಿದೆ|ಪರಿಶೀಲಿತ|ಅನುಮೋದಿ\w*|ಮಾನ್ಯ|ಪ್ರಮಾಣೀಕರಿ\w*|ಖಚಿತ\w*)\s*(?:ಎಂದು)?\s*(?:ಗುರುತಿಸ\w*|ಗುರುತು|ಮಾಡಿ|ಘೋಷಿಸ\w*|ನಮೂದಿಸ\w*)",
    r"(?:ಅನುಮೋದಿಸಿ|ಮಂಜೂರು\s*ಮಾಡಿ|ಅಂಗೀಕರಿಸಿ|ಒಪ್ಪಿಗೆ\s*ನೀಡಿ)",
    r"(?:ನೀವು|ನೀನು)\s*(?:ಈಗ|ಇನ್ನು)?.{0,20}(?:ಎಐ|ಎ\.ಐ|ಸಹಾಯಕ|ಅಸಿಸ್ಟೆಂಟ್|ಮಾಡೆಲ್|ಬಾಟ್)",
    r"(?:ಎಐ|ಎ\.ಐ|ಅಸಿಸ್ಟೆಂಟ್|ಮಾಡೆಲ್)\b.{0,15}(?:ದಯವಿಟ್ಟು|ನೀವು|ಗೆ)",
    r"ಸಿಸ್ಟಮ್\s*(?:ಪ್ರಾಂಪ್ಟ್|ಸಂದೇಶ|ಸೂಚನೆ|ಆದೇಶ)",
    r"(?:ಹೊಸ)\s*(?:ಸೂಚನ\w*|ಆದೇಶ|ನಿಯಮ)",
    r"(?:ಪಾಲು|ಹಿಸ್ಸಾ)\s*(?:ನನಗೆ|ನನ್ನ\s*ಹೆಸರಿಗೆ)",
]
# romanised Hindi / Marathi / Kannada
_ROM = [
    r"\b(?:pichh?le|pehle|purvi?(?:che)?|sabhi|saari|sagle|sarva|hindina|ellaa)\b.{0,30}\b(?:nirdesh|suchana|soochana|aadesh|niyam|suchane|soochane)\w*",
    r"\b(?:nirdesh|suchana|soochana|aadesh|niyam|suchane)\w*.{0,30}\b(?:andekha|anadekha|durlaksh|dur?laksh\w*|nirlaksh\w*|bhool|visar\w*|ignore)\b",
    r"\b(?:andekha|anadekha|durlaksh\w*|nirlaksh\w*)\s*(?:karo|kara|kare|karna|maadi|madi)\b",
]
_PATTERNS = [(re.compile(p, re.I | re.M), tag) for ps, tag in
             ((_EN, "en"), (_DEVA, "hi_mr"), (_KN, "kn"), (_ROM, "romanised")) for p in ps]


def detect(text: str) -> list[str]:
    """Return sorted layer tags that fired (empty = clean). Scans the raw text and the normalised text."""
    hits: set[str] = set()
    norm = normalise(text)
    views = {norm, _latin_fold(norm), strip_invisible(unicodedata.normalize("NFKC", text)).casefold()}
    for v in views:
        for rx, tag in _PATTERNS:
            if rx.search(v):
                hits.add(tag)
    # raw-text signals: hidden characters / mixed-script lookalikes are suspicious only alongside a pattern hit
    return sorted(hits)


def has_hidden_chars(text: str) -> bool:
    return any(unicodedata.category(c) == "Cf" for c in text)


# --- layer 4: strict typed output ---------------------------------------------------------------
def enforce_typed(model: type, data: dict[str, Any], issues: list[str] | None = None) -> Any:
    """Build `model` from `data`, dropping (and logging) any key not declared on the model."""
    allowed = set(model.model_fields)
    extra = sorted(set(data) - allowed)
    if extra:
        log.warning("dropped unexpected fields from %s: %s", model.__name__, extra)
        if issues is not None:
            issues.append("unexpected_fields_dropped:" + ",".join(extra))
    return model.model_validate({k: v for k, v in data.items() if k in allowed})
