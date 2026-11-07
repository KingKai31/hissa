from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from . import pdfio
from .common import clean_id, collect, flag_injection, q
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


def parse_extent(raw: str) -> Area:
    """'A-G[-anas]' acre-guntas(-anas); 40 guntas = 1 acre, 16 anas = 1 gunta."""
    m = re.match(r"^\s*(\d+)(?:\s*[-.]\s*(\d+))?(?:\s*[-.]\s*(\d+))?", raw)
    if not m:
        return Area(raw=raw)
    a, g, an = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    acres = Decimal(a) + Decimal(g) / 40 + Decimal(an) / 640
    return Area(raw=raw, value=q(acres), unit="acre", hectares=q(acres * Decimal("0.404686")))


def parse_text(text: str, qr_payload: str | None = None) -> LandRecord:
    issues: list[str] = []
    flag_injection(text, issues)
    f = collect(text, LABELS)
    one = lambda k: (f[k][0].strip() if k in f else None)  # noqa: E731
    idv = lambda k: (clean_id(f[k][0]) if k in f else None)  # noqa: E731
    return LandRecord(
        jurisdiction=Jurisdiction.KA,
        doc_type=DocType.RTC,
        district=one("district"),
        taluka=one("taluka"),
        hobli=one("hobli"),
        village=one("village"),
        survey_no=idv("survey_no"),
        hissa_no=idv("hissa_no"),
        khata_no=idv("khata_no"),
        area=parse_extent(f["area"][0]) if "area" in f else None,
        owners=f.get("owner", []),
        other_rights=f.get("rights", []),
        mutation_numbers=[x for v in f.get("mutation", []) for x in re.split(r"[,;\s]+", v) if x],
        qr_payload=qr_payload,
        issues=issues,
    )


def parse_pdf(path: str | Path | bytes, trust_roots=None) -> LandRecord:
    rec = parse_text(pdfio.extract_text(path), qr_payload=pdfio.decode_qr(path))
    rec.signature = pdfio.check_signature(path, trust_roots)
    return rec
