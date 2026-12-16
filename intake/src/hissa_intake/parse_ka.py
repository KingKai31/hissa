from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from . import pdfio
from . import guard
from .common import clean_id, collect, flag_injection, norm_digits, ocr_digits_if_numeric, q, valid_id, valid_name, valid_names
from .models import Area, DocType, Jurisdiction, LandRecord

LABELS: dict[str, list[str]] = {
    "district": [r"district", r"ಜಿಲ್ಲೆ"],
    "taluka": [r"taluk(?:a)?", r"ತಾಲ್ಲೂಕು", r"ತಾಲೂಕು"],
    "hobli": [r"hobli", r"ಹೋಬಳಿ"],
    "village": [r"village", r"ಗ್ರಾಮ"],
    "survey_no": [r"survey\s*(?:no\.?|number)", r"ಸರ್ವೆ\s*ನಂಬರ್"],
    "hissa_no": [r"hissa\s*(?:no\.?)?", r"ಹಿಸ್ಸಾ"],
    "khata_no": [r"khata\s*(?:no\.?)?", r"ಖಾತೆ\s*ಸಂಖ್ಯೆ"],
    "area": [r"extent", r"area", r"ವಿಸ್ತೀರ್ಣ"],
    "owner": [r"owner(?:\W?s)?\s*name", r"owner", r"ಮಾಲೀಕರ\s*ಹೆಸರು", r"ಖಾತೆದಾರರ\s*ಹೆಸರು"],
    "rights": [r"liabilit(?:y|ies)", r"mortgage", r"loan", r"encumbrance", r"ಋಣಭಾರ"],
    "mutation": [r"mutation\s*(?:no\.?|numbers?)", r"MR\s*(?:no\.?)?", r"ಮ್ಯುಟೇಷನ್"],
}


CANON: dict[str, list[str]] = {
    "district": ["district"], "taluka": ["taluk", "taluka"], "hobli": ["hobli"], "village": ["village"],
    "survey_no": ["survey no", "survey number"], "hissa_no": ["hissa no", "hissa"], "khata_no": ["khata no"],
    "area": ["extent", "area"], "owner": ["owner name", "owner"], "rights": ["liability", "liabilities", "mortgage", "encumbrance"],
    "mutation": ["mutation no", "mutation number", "mr no"],
}


def parse_extent(raw: str) -> Area:
    """'A-G[-anas]' acre-guntas(-anas); 40 guntas = 1 acre, 16 anas = 1 gunta. Tolerates OCR O/l and spaces."""
    mm = re.match(r"^\s*([\dOolI]+(?:\s*[-.]\s*[\dOolI]+){0,2})", norm_digits(raw))
    if mm and re.fullmatch(r"[\d\s\-.]+", ocr_digits_if_numeric(mm.group(1)).strip()):
        raw = ocr_digits_if_numeric(mm.group(1)) + norm_digits(raw)[mm.end():]
    m = re.match(r"^\s*(\d+)(?:\s*[-.]\s*(\d+))?(?:\s*[-.]\s*(\d+))?", raw)
    if not m:
        return Area(raw=raw)
    a, g, an = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    acres = Decimal(a) + Decimal(g) / 40 + Decimal(an) / 640
    return Area(raw=raw, value=q(acres), unit="acre", hectares=q(acres * Decimal("0.404686")))


def parse_text(text: str, qr_payload: str | None = None) -> LandRecord:
    issues: list[str] = []
    flag_injection(text, issues)
    f = collect(text, LABELS, CANON)
    one = lambda k: (f[k][0].strip() if k in f else None)  # noqa: E731
    idv = lambda k: valid_id(clean_id(f[k][0]), issues, k) if k in f else None  # noqa: E731
    nm = lambda k: valid_name(f[k][0]) if k in f else None  # noqa: E731
    data = dict(
        jurisdiction=Jurisdiction.KA,
        doc_type=DocType.RTC,
        district=nm("district"),
        taluka=nm("taluka"),
        hobli=nm("hobli"),
        village=nm("village"),
        survey_no=idv("survey_no"),
        hissa_no=idv("hissa_no"),
        khata_no=idv("khata_no"),
        area=parse_extent(f["area"][0]) if "area" in f else None,
        owners=valid_names(f.get("owner", [])),
        other_rights=f.get("rights", []),
        mutation_numbers=[x for v in f.get("mutation", []) for x in re.split(r"[,;\s]+", v) if x],
        qr_payload=qr_payload,
        issues=issues,
    )
    return guard.enforce_typed(LandRecord, data, issues)


def parse_pdf(path: str | Path | bytes, trust_roots=None) -> LandRecord:
    rec = parse_text(pdfio.extract_text(path), qr_payload=pdfio.decode_qr(path))
    rec.signature = pdfio.check_signature(path, trust_roots)
    return rec
