"""Document-parser field accuracy on synthetic land records with known ground truth.

Honest scope: documents are generated here from the vocabulary the parsers are built for (EN / Marathi /
Kannada labels), so the 'clean' stratum is an upper bound. The 'noisy' stratum applies layout/OCR-style
damage a real scan would have. No real 7/12 or RTC is used (data/raw is empty by rule)."""
from __future__ import annotations

import io
import random
from decimal import Decimal

from . import paths
from .stats import prop

SYN = "synthetic"
DEV = str.maketrans("0123456789", "०१२३४५६७८९")
KAN = str.maketrans("0123456789", "೦೧೨೩೪೫೬೭೮೯")

MH_L = {"district": ("District", "जिल्हा"), "taluka": ("Taluka", "तालुका"), "village": ("Village", "गाव"),
        "survey_no": ("Survey No", "सर्वे नंबर"), "hissa_no": ("Hissa No", "हिस्सा नंबर"), "area": ("Area", "क्षेत्र"),
        "owner": ("Owner", "खातेदार"), "mutation": ("Mutation No", "फेरफार क्रमांक"),
        "verification": ("Verification No", "पडताळणी क्रमांक")}
KA_L = {"district": ("District", "ಜಿಲ್ಲೆ"), "taluka": ("Taluk", "ತಾಲೂಕು"), "hobli": ("Hobli", "ಹೋಬಳಿ"),
        "village": ("Village", "ಗ್ರಾಮ"), "survey_no": ("Survey No", "ಸರ್ವೆ ನಂಬರ್"), "hissa_no": ("Hissa No", "ಹಿಸ್ಸಾ"),
        "area": ("Extent", "ವಿಸ್ತೀರ್ಣ"), "owner": ("Owner Name", "ಮಾಲೀಕರ ಹೆಸರು"), "mutation": ("MR No", "ಮ್ಯುಟೇಷನ್")}
PLACES = {"MH": ["Wadgaon", "Shirur", "Karjat", "Pandhare", "Haveli", "Baramati", "Akkalkot", "Hannur"],
          "KA": ["Hosahalli", "Nagenahalli", "Kuduru", "Belur", "Tumkur", "Sira", "Gubbi", "Hirehalli"]}


def _truth(r: random.Random, st: str) -> dict:
    from hissa_case.generator import LEX
    lex = LEX[st]
    nm = lambda: " ".join([r.choice(lex["m"])[0]] + ([r.choice(lex["s"])[0]] if lex["s"] else []))  # noqa: E731
    t = {"district": r.choice(PLACES[st]), "taluka": r.choice(PLACES[st]), "village": r.choice(PLACES[st]),
         "survey_no": str(r.randint(1, 999)), "hissa_no": f"{r.randint(1, 20)}{r.choice(['', 'A', 'B'])}",
         "owners": [nm() for _ in range(r.randint(1, 3))],
         "mutation": [str(r.randint(100, 9999)) for _ in range(r.randint(1, 3))]}
    if st == "MH":
        h, a, s = r.randint(0, 9), r.randint(0, 99), r.randint(0, 99)
        t["area_raw"] = f"{h}.{a:02d}.{s:02d} H.R"
        t["hectares"] = (Decimal(h) + Decimal(a) / 100 + Decimal(s) / 10000).quantize(Decimal("0.0001"))
        t["verification"] = "".join(r.choice("0123456789") for _ in range(16))
    else:
        t["hobli"] = r.choice(PLACES[st])
        ac, g = r.randint(0, 30), r.randint(0, 39)
        t["area_raw"] = f"{ac}-{g:02d}"
        t["hectares"] = ((Decimal(ac) + Decimal(g) / 40) * Decimal("0.404686")).quantize(Decimal("0.0001"))
        t["mutation"] = [f"MR-{m}" for m in t["mutation"]]
    return t


def _render(r: random.Random, st: str, t: dict, noisy: bool, native_labels: bool = True) -> str:
    L = MH_L if st == "MH" else KA_L
    marathi = (r.random() < 0.4) if (st == "MH" and native_labels) else False  # label language (KA labels also stay English here)
    lines = ["Maharashtra Land Record - 7/12 (Satbara) - SYNTHETIC" if st == "MH" else "Karnataka RTC (Pahani) - SYNTHETIC"]

    def lab(k):
        return L[k][1] if marathi else L[k][0]

    def line(k, v):
        sep = ": "
        if noisy:
            x = r.random()
            sep = ": " if x < 0.75 else (" - " if x < 0.85 else (" " if x < 0.9 else " : "))
        return f"{lab(k)}{sep}{v}"

    for k in ("district", "taluka", "hobli", "village", "survey_no", "hissa_no"):
        if k in L:
            lines.append(line(k, t.get(k, "")))
    lines.append(line("area", t["area_raw"]))
    for o in t["owners"]:
        lines.append(line("owner", o))
    lines.append(line("mutation", ", ".join(t["mutation"])))
    if st == "MH":
        v = t["verification"]
        lines.append(line("verification", f"{v[:4]} {v[4:8]} {v[8:12]} {v[12:]}"))
    if noisy:
        r.shuffle(lines)
        lines = [("  " + ln + "  ") if r.random() < 0.3 else ln for ln in lines]
    txt = "\n".join(lines)
    if marathi:
        txt = txt.translate({ord(c): DEV[ord(c)] for c in "0123456789"}) if not noisy else txt
    return txt


def _score(st: str, t: dict, rec) -> dict[str, bool]:
    f = {"district": rec.district == t["district"], "taluka": rec.taluka == t["taluka"],
         "village": rec.village == t["village"], "survey_no": rec.survey_no == t["survey_no"],
         "hissa_no": rec.hissa_no == t["hissa_no"],
         "area_ha": bool(rec.area and rec.area.hectares == t["hectares"]),
         "owners": rec.owners == t["owners"], "mutations": rec.mutation_numbers == t["mutation"]}
    if st == "MH":
        f["verification_no"] = rec.verification_no == t["verification"]
    else:
        f["hobli"] = rec.hobli == t["hobli"]
    return f


def _pdf(lines: list[str]) -> bytes:
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pageCompression=0)
    y = 800
    for ln in lines:
        c.drawString(40, y, ln)
        y -= 18
    c.save()
    return b.getvalue()


def run(n_per_cell: int = 150, n_pdf: int = 60) -> list[dict]:
    from hissa_intake import parse_ka, parse_mh

    out = []
    for stratum, noisy in (("clean", False), ("noisy", True)):
        r = random.Random(f"parser-{stratum}")
        fld_ok = fld_n = rec_ok = rec_n = 0
        per: dict[str, list[int]] = {}
        for st, mod in (("MH", parse_mh), ("KA", parse_ka)):
            for _ in range(n_per_cell):
                t = _truth(r, st)
                s = _score(st, t, mod.parse_text(_render(r, st, t, noisy)))
                rec_n += 1
                rec_ok += all(s.values())
                for k, v in s.items():
                    fld_n += 1
                    fld_ok += v
                    p = per.setdefault(f"{st}.{k}", [0, 0])
                    p[0] += v
                    p[1] += 1
        worst = sorted(per.items(), key=lambda kv: kv[1][0] / kv[1][1])[:3]
        out.append(prop(f"parser.field_{stratum}", f"Parsed fields correct ({stratum} text)", "document parser", SYN,
                        fld_ok, fld_n,
                        note=("In-vocabulary text, upper bound. " if not noisy else
                              "Shuffled lines, odd separators (' - ', no colon), padding; Marathi labels. ")
                             + "Lowest fields: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in worst)))
        out.append(prop(f"parser.record_{stratum}", f"Whole record fully correct ({stratum} text)", "document parser",
                        SYN, rec_ok, rec_n, note=f"{n_per_cell} MH + {n_per_cell} KA records; every field must match."))
    # real PDF text-extraction path (English labels, reportlab text layer)
    r = random.Random("parser-pdf")
    ok = n = 0
    for st, mod in (("MH", parse_mh), ("KA", parse_ka)):
        for _ in range(n_pdf // 2):
            t = _truth(r, st)
            rec = mod.parse_pdf(_pdf(_render(r, st, t, False, native_labels=False).splitlines()))
            s = _score(st, t, rec)
            ok += sum(s.values())
            n += len(s)
    out.append(prop("parser.pdf_field", "Parsed fields correct (generated PDFs, text-layer extraction)",
                    "document parser", SYN, ok, n, note=f"{n_pdf} PDFs through pdfplumber; digital text layer only, "
                    "no scans/OCR, English labels."))
    return out
