from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from . import pdfio
from . import guard
from .common import (clean_id, collect, flag_injection, norm_digits, ocr_digits_if_numeric, parse_verification_no, q,
                     valid_id, valid_name, valid_names)
from .models import Area, DocType, Jurisdiction, LandRecord

LABELS: dict[str, list[str]] = {
    "district": [r"district", r"जिल्हा"],
    "taluka": [r"taluka", r"तालुका"],
    "village": [r"village", r"गाव"],
    "survey_no": [r"survey\s*(?:no\.?|number)", r"gat\s*(?:no\.?)?", r"सर्वे\s*नंबर", r"भूमापन\s*क्रमांक", r"गट\s*नंबर"],
    "hissa_no": [r"hissa\s*(?:no\.?)?", r"sub[- ]?division", r"उपविभाग", r"हिस्सा\s*नंबर"],
    "khata_no": [r"khata\s*(?:no\.?)?", r"account\s*(?:no\.?)?", r"खाते\s*क्रमांक", r"खाता\s*क्रमांक"],
    "area": [r"area", r"क्षेत्र"],
    "owner": [r"owner", r"occupant", r"खातेदार", r"भोगवटादार"],
    "rights": [r"other\s*rights", r"boja", r"encumbrance", r"charges?", r"इतर\s*अधिकार", r"बोजा"],
    "mutation": [r"mutation\s*(?:no\.?|numbers?)", r"ferfar\s*(?:no\.?)?", r"फेरफार\s*क्रमांक"],
    "verification": [r"verification\s*(?:no\.?|number)", r"पडताळणी\s*क्रमांक"],
}


CANON: dict[str, list[str]] = {
    "district": ["district"], "taluka": ["taluka"], "village": ["village"], "survey_no": ["survey no", "survey number"],
    "hissa_no": ["hissa no", "hissa"], "khata_no": ["khata no"], "area": ["area"], "owner": ["owner", "occupant"],
    "rights": ["other rights", "encumbrance"], "mutation": ["mutation no", "mutation number", "ferfar no"],
    "verification": ["verification no", "verification number"],
}
NUMERIC = frozenset({"verification", "mutation"})
_NUM = r"[\dOolI]+"


def parse_area(raw: str) -> Area:
    """'a.b[.c] H.R' = hectare.are[.sqm]; value in hectares. Tolerates spaces around dots and OCR O/l."""
    mm = re.match(rf"^\s*({_NUM}(?:\s*\.\s*{_NUM}){{0,2}})", norm_digits(raw))
    if mm:
        raw_num = re.sub(r"\s+", "", ocr_digits_if_numeric(mm.group(1)))
        raw = raw_num + norm_digits(raw)[mm.end():] if re.fullmatch(r"[\d.]+", raw_num) else raw
    m = re.match(r"^\s*(\d+)(?:\.(\d+))?(?:\.(\d+))?", raw)
    if not m:
        return Area(raw=raw)
    h, a, s = int(m.group(1)), m.group(2), m.group(3)
    val = Decimal(h)
    if a is not None:
        val += Decimal(int(a)) / 100
    if s is not None:
        val += Decimal(int(s)) / 10000
    return Area(raw=raw, value=q(val), unit="hectare", hectares=q(val))


def _doc_type(text: str) -> DocType:
    t = text.lower()
    if ("ferfar" in t and "7/12" not in t) or "फेरफार नोंदवही" in t:
        return DocType.FERFAR
    if re.search(r"\b8[- ]?a\b", t) or "आठ अ" in t:
        return DocType.FORM_8A
    return DocType.SATBARA


def parse_text(text: str, qr_payload: str | None = None) -> LandRecord:
    issues: list[str] = []
    flag_injection(text, issues)
    f = collect(text, LABELS, CANON, NUMERIC)
    one = lambda k: (f[k][0].strip() if k in f else None)  # noqa: E731
    idv = lambda k: valid_id(clean_id(f[k][0]), issues, k) if k in f else None  # noqa: E731
    nm = lambda k: valid_name(f[k][0]) if k in f else None  # noqa: E731
    data = dict(
        jurisdiction=Jurisdiction.MH,
        doc_type=_doc_type(norm_digits(text)),
        district=nm("district"),
        taluka=nm("taluka"),
        village=nm("village"),
        survey_no=idv("survey_no"),
        hissa_no=idv("hissa_no"),
        khata_no=idv("khata_no"),
        area=parse_area(f["area"][0]) if "area" in f else None,
        owners=valid_names(f.get("owner", [])),
        other_rights=f.get("rights", []),
        mutation_numbers=[ocr_digits_if_numeric(x) for v in f.get("mutation", []) for x in re.split(r"[,;\s]+", v) if x],
        verification_no=parse_verification_no(f.get("verification"), issues),
        qr_payload=qr_payload,
        issues=issues,
    )
    return guard.enforce_typed(LandRecord, data, issues)


def parse_pdf(path: str | Path | bytes, trust_roots=None) -> LandRecord:
    rec = parse_text(pdfio.extract_text(path), qr_payload=pdfio.decode_qr(path))
    rec.signature = pdfio.check_signature(path, trust_roots)
    return rec
