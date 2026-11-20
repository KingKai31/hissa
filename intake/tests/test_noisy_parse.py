from decimal import Decimal

from hissa_intake import parse_ka, parse_mh
from hissa_intake.common import match_label, norm_digits


def test_no_colon_and_dash_separators():
    rec = parse_mh.parse_text("District Pune\nTaluka - Haveli\nVillage : Testgaon\nSurvey No 45\nHissa No 2A")
    assert (rec.district, rec.taluka, rec.village, rec.survey_no, rec.hissa_no) == ("Pune", "Haveli", "Testgaon", "45", "2A")


def test_verification_no_with_spaces_and_no_colon():
    rec = parse_mh.parse_text("Verification No 1234 5678 9012 3456")
    assert rec.verification_no == "1234567890123456"


def test_verification_wrapped_and_ocr_letters():
    assert parse_mh.parse_text("Verification No: 1234 5678\n9012 3456").verification_no == "1234567890123456"
    assert parse_mh.parse_text("Verification No: 1234 5678 9O12 3456").verification_no == "1234567890123456"


def test_devanagari_and_kannada_digits():
    assert norm_digits("४५ ೧೨೩ ٤٥") == "45 123 45"
    rec = parse_mh.parse_text("सर्वे नंबर ४५\nफेरफार क्रमांक १२३४, १२५०\nपडताळणी क्रमांक १२३४ ५६७८ ९०१२ ३४५६")
    assert rec.survey_no == "45" and rec.mutation_numbers == ["1234", "1250"]
    assert rec.verification_no == "1234567890123456"


def test_column_bleed_split():
    rec = parse_mh.parse_text("District: Pune    Taluka: Haveli    Village: Testgaon")
    assert (rec.district, rec.taluka, rec.village) == ("Pune", "Haveli", "Testgaon")


def test_value_on_next_line():
    rec = parse_mh.parse_text("Village:\nTestgaon\nOwner:\nRamesh Patil")
    assert rec.village == "Testgaon" and rec.owners == ["Ramesh Patil"]


def test_fuzzy_label_typos():
    rec = parse_mh.parse_text("Dstrict: Pune\nTalukaa: Haveli\nVilage: Testgaon\nSurvey Nmber: 45")
    assert (rec.district, rec.taluka, rec.village, rec.survey_no) == ("Pune", "Haveli", "Testgaon", "45")
    assert match_label("Random remark: nothing", parse_mh.LABELS, parse_mh.CANON) is None


def test_area_tolerant():
    assert parse_mh.parse_text("Area: 0 . 45 . 50 H.R").area.hectares == Decimal("0.4550")
    assert parse_mh.parse_text("क्षेत्र: ०.४५.५०").area.hectares == Decimal("0.4550")
    assert parse_ka.parse_text("Extent: 1O-20").area.value == Decimal("10.5000")


def test_owner_name_label_beats_owner_ka():
    rec = parse_ka.parse_text("Owner Name Ramegowda\nOwner Name - Lakshmamma")
    assert rec.owners == ["Ramegowda", "Lakshmamma"]


def test_invalid_id_dropped_with_issue():
    rec = parse_mh.parse_text("Survey No: 45 ### !!")
    assert rec.survey_no is None and "survey_no_invalid" in rec.issues


def test_noisy_fixture_accuracy():
    """Same generator/seed as the evaluation report (eval/hissa_eval/parser.py), inlined to keep intake standalone."""
    import random
    r = random.Random(7)
    ok = n = 0
    names = ["Wadgaon", "Shirur", "Karjat", "Haveli"]
    seps = [": ", " - ", " ", " : "]
    for _ in range(100):
        v = "".join(r.choice("0123456789") for _ in range(16))
        vals = {"District": r.choice(names), "Taluka": r.choice(names), "Village": r.choice(names),
                "Survey No": str(r.randint(1, 999)), "Hissa No": f"{r.randint(1, 20)}A",
                "Verification No": f"{v[:4]} {v[4:8]} {v[8:12]} {v[12:]}"}
        lines = [f"{k}{r.choice(seps)}{x}" for k, x in vals.items()]
        r.shuffle(lines)
        rec = parse_mh.parse_text("\n".join(("  " + ln + "  ") if r.random() < .3 else ln for ln in lines))
        got = (rec.district, rec.taluka, rec.village, rec.survey_no, rec.hissa_no, rec.verification_no)
        exp = (vals["District"], vals["Taluka"], vals["Village"], vals["Survey No"], vals["Hissa No"], v)
        ok += sum(a == b for a, b in zip(got, exp))
        n += 6
    assert ok / n >= 0.99
