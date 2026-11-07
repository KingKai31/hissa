import re
from datetime import date

import pytest
from fontTools.ttLib import TTFont
from pydantic import ValidationError

from hissa_packets import *  # noqa
from hissa_packets.api import router
from hissa_packets.pdfkit import FONT_DIR, has_fraction, NO_GUARANTEE, qr_payload
from hissa_rules import FamilyCase
from conftest import pdf_text

SHA = "a" * 64
FAM = {"state": "MH", "deceased": {"id": "owner", "gender": "M", "death_date": "2015-03-01", "personal_law": "HINDU"},
       "property_type": "separate",
       "persons": [{"id": "W", "gender": "F", "alive": True, "spouse_ids": ["owner"]},
                   {"id": "S", "gender": "M", "alive": True, "parent_ids": ["owner", "W"]},
                   {"id": "D", "gender": "F", "alive": True, "parent_ids": ["owner", "W"]}]}


def mh():
    return MHPacketInput(
        case_id="CASE-MH-ONE", parcel_id="GAT-12",
        deceased={"name": "रामचंद्र पाटील", "date_of_death": "2015-03-01", "village": "Wagholi",
                  "taluka": "Haveli", "district": "Pune", "death_certificate_ref": "DC-77"},
        heirs=[{"name": "Sita Patil", "relation": "widow", "statement_recorded_on": "2024-05-01"},
               {"name": "Ram Patil", "relation": "son"}, {"name": "Gita Patil", "relation": "daughter"}],
        documents=[{"title": "Death certificate", "sha256": SHA}],
        same_person=[{"name_a": "Ramchandra Patil", "name_b": "Ramchand Patil", "doc_a": "7/12 extract", "doc_b": "Ration card"}])


def ka():
    return KAPacketInput(
        case_id="CASE-KA-ONE", parcel_id="SY-45", village="Hosahalli", taluka="Sira", district="Tumakuru",
        deceased_name="ರಾಮಪ್ಪ", tree=[{"id": "a", "name": "ರಾಮಪ್ಪ", "relation": "deceased", "alive": False},
                                       {"id": "b", "name": "Lakshmi", "relation": "widow", "parent_id": "a"}],
        affidavits=[{"title": "Heirship affidavit", "deponent": "Lakshmi"}],
        death_certificates=[{"name": "ರಾಮಪ್ಪ", "date_of_death": "2020-01-02", "cert_ref": "KA-DC-1"}])


def test_no_fractions_in_revenue_packets():
    for p in (build_mh_packet(mh()), build_ka_packet(ka()), build_pacs_checklist("CASE-X-ONE", "MH"),
              build_batch_cover(BatchInput(state="MH", village="V", taluka="T", district="D", camp_date=date(2026, 12, 1),
                                           items=[{"case_id": "CASE-MH-ONE", "packet_sha256": SHA, "parcel_id": "GAT-12"}]))):
        t = pdf_text(p.pdf)
        assert not has_fraction(t)
        assert NO_GUARANTEE in t.replace("\n", " ")
        assert "share" not in p.manifest.get("sections", []) 


def test_inputs_reject_fractions_and_share_fields():
    d = mh().model_dump(mode="json")
    d["heirs"][0]["relation"] = "son 1/2"
    with pytest.raises(ValidationError):
        MHPacketInput(**d)
    d = mh().model_dump(mode="json")
    d["heirs"][0]["share"] = "1/2"
    with pytest.raises(ValidationError):
        MHPacketInput(**d)


def test_ka_footer_and_mh_contents():
    assert "Input for VAO inquiry, not verified by Hissa" in pdf_text(build_ka_packet(ka()).pdf).replace("\n", " ")
    t = pdf_text(build_mh_packet(mh()).pdf)
    assert SHA in t and "one and the same person" in t and "recorded separately" in t


def test_qr_payload_no_pii():
    for p, names in ((build_mh_packet(mh()), ["Patil", "Sita", "Wagholi"]), (build_ka_packet(ka()), ["Lakshmi", "Hosahalli"])):
        q = p.manifest["qr_payload"]
        assert re.fullmatch(r"hissa:v1:[A-Za-z0-9-]+:[0-9a-f]{64}", q)
        assert q == qr_payload(p.manifest["case_id"], p.manifest["content_sha256"])
        assert not any(n in q for n in names)
        assert not any(n in str(p.manifest) for n in names)  # manifest PII-free too


def test_packets_deterministic():
    assert build_mh_packet(mh()).pdf == build_mh_packet(mh()).pdf


def test_fonts_render_indic():
    for fn, text in (("NotoSansDevanagari-Regular.ttf", "रामचंद्र पाटील वारस नोंद"),
                     ("NotoSansKannada-Regular.ttf", "ರಾಮಪ್ಪ ಪೌತಿ ಖಾತೆ")):
        cmap = TTFont(FONT_DIR / fn).getBestCmap()
        assert all(ord(c) in cmap for c in text if c != " ")
    assert "रामचंद्र पाटील" in " ".join(pdf_text(build_mh_packet(mh()).pdf).split())
    assert "ರಾಮಪ್ಪ" in pdf_text(build_ka_packet(ka()).pdf)


def test_family_view_computed_and_undetermined():
    t = pdf_text(build_family_view(FamilyViewInput(case_id="CASE-FAM-ONE", family=FamilyCase(**FAM))).pdf)
    assert "1/3" in t and "HSA_S10_R1" in t
    bad = {**FAM, "deceased": {**FAM["deceased"], "personal_law": "MUSLIM"}}
    p = build_family_view(FamilyViewInput(case_id="CASE-FAM-ONE", family=FamilyCase(**bad)))
    t = "\n".join(l for l in pdf_text(p.pdf).splitlines() if "CASE-FAM-ONE" not in l and not l.startswith("Page"))
    assert "Undetermined — free legal aid (DLSA)" in t
    assert not re.search(r"\d", t)  # no numbers at all
    assert "Default share" not in t


def card_in(**kw):
    base = dict(case_id="CASE-L-ONE", parcel_id="GAT-12", state="MH", mutation="RECORDED", succession="COMPUTED",
                heirs_documented=True, value={"grade": "B", "p10": 250000})
    return LendabilityInput(**{**base, **kw})


@pytest.mark.parametrize("kw,colour,heir", [
    ({}, "green", "complete"),
    ({"mutation": "PENDING"}, "amber", "complete"),
    ({"succession": "COMPUTED_WITH_ASSUMPTIONS"}, "amber", "complete"),
    ({"heirs_documented": False}, "amber", "incomplete"),
    ({"dispute": True}, "red", "complete"),
    ({"succession": "UNDETERMINED"}, "red", "undetermined"),
    ({"mutation": "NOT_STARTED"}, "red", "complete"),
])
def test_card_colour(kw, colour, heir):
    c = build_card(card_in(**kw))
    assert c.title_status.value == colour and c.heir_status.value == heir
    assert [a.action for a in c.actions] == (["open_case"] if colour == "red" else [])


def test_card_value_and_abstain():
    assert build_card(card_in()).value.lender_p10 == 250000
    c = build_card(card_in(value={"grade": "ABSTAIN"}))
    assert c.value.lender_p10 is None and c.value.grade == "ABSTAIN"
    with pytest.raises(ValidationError):
        card_in(value={"grade": "A"})


def test_cgtmse_only_for_trader_units():
    assert not any("CGTMSE" in n for n in build_card(card_in()).route_notes)
    assert any("CGTMSE" in n for n in build_card(card_in(borrower="TRADER")).route_notes)


def test_charges_never_mixed():
    mhc, kac = build_card(card_in(state="MH")), build_card(card_in(state="KA"))
    mt, kt = pdf_text(card_pdf(mhc)[0]), pdf_text(card_pdf(kac)[0])
    assert "MCS Act s.48" in mt and "1974" in mt
    assert not re.search(r"Karnataka|boja|Boja|RTC", mt)
    assert "Karnataka Agricultural Credit Operations Act 1974" in kt and "Boja" in kt
    assert not re.search(r"MCS|Maharashtra|\bMH\b", kt)
    assert not re.search(r"Karnataka|boja|Boja|RTC", str(mhc.model_dump()))
    assert not re.search(r"MCS|\bMH\b", str(kac.model_dump()))
    with pytest.raises(ValidationError):
        card_in(state="KA", recorded_charges=["MCS_S48"])


def test_router():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app = FastAPI(); app.include_router(router)
    c = TestClient(app)
    body = card_in(dispute=True).model_dump(mode="json")
    r = c.post("/lendability/card", json=body).json()
    assert r["title_status"] == "red" and r["actions"][0]["action"] == "open_case"
    assert c.post("/lendability/card.pdf", json=body).content.startswith(b"%PDF")
    assert c.post("/lendability/card", json={**body, "name": "x"}).status_code == 422


# --- complex-script shaping -------------------------------------------------
from hissa_packets import shaping  # noqa: E402

WORDS = {"deva": ["क्षत्रिय", "श्रीकृष्ण"], "knda": ["ಶ್ರೀನಿವಾಸ", "ಕ್ಷೇತ್ರ"]}


def test_shaped_glyph_sequences():
    g = lambda w, s: [x[0] for x in shaping.shape(w, s)]  # noqa: E731
    k = g("क्षत्रिय", "deva")
    assert k == ["k_ssa-deva", "iMatra-deva.04", "t_ra-deva", "ya-deva"]  # conjuncts formed, i-matra reordered before
    s = g("श्रीकृष्ण", "deva")
    assert s[0] == "sh_ra-deva" and len(s) == 6
    for w in WORDS["deva"]:
        assert len(shaping.shape(w, "deva")) < len(w)
    kn = g("ಕ್ಷೇತ್ರ", "knda")
    assert kn[0] == "kassevowelknda" and "rasubscriptknda" in kn and len(kn) < len("ಕ್ಷೇತ್ರ")
    assert "rasubscriptknda" in g("ಶ್ರೀನಿವಾಸ", "knda")


class _Rec:
    def __init__(self): self.drawn = []
    def setFont(self, f, s): self.f = f
    def drawString(self, x, y, t): self.drawn.append((self.f, t))
    def beginText(self, x, y): return _T()
    def drawText(self, t): pass


class _T:
    def __getattr__(self, n): return lambda *a, **k: None


def test_drawn_glyphs_are_the_shaped_sequence():
    from hissa_packets.pdfkit import S
    for script, words in WORDS.items():
        for w in words:
            f = shaping.Shaped(w, S["p"])
            f.wrap(400, 100)
            f.canv = _Rec()
            f.draw()
            got = [(fn, ord(ch) - shaping.PUA) for fn, t in f.canv.drawn for ch in t]
            want = [(shaping.FONTS[script][2], x[1]) for x in shaping.shape(w, script)]
            assert got == want


def test_samples_use_shaped_fonts_and_stay_searchable():
    from hissa_packets.samples import build_samples
    for pdf in build_samples().values():
        assert b"NotoSansDevanagari" in pdf or b"NotoSansKannada" in pdf
    mh_pdf, ka_pdf = build_samples()["mh"], build_samples()["ka"]
    assert "क्षत्रिय" in pdf_text(mh_pdf) and "श्रीकृष्ण" in pdf_text(mh_pdf)
    assert "ಶ್ರೀನಿವಾಸ" in pdf_text(ka_pdf) and "ಕ್ಷೇತ್ರ" in pdf_text(ka_pdf)


# --- layout: no duplicates ---------------------------------------------------
def test_checklist_items_once_per_packet():
    from hissa_packets.revenue import PACS_ITEMS
    for p in (build_mh_packet(mh()), build_ka_packet(ka()), build_pacs_checklist("CASE-X-ONE", "KA")):
        t = " ".join(pdf_text(p.pdf).split())
        for item, _ in PACS_ITEMS:
            assert t.count(item) == 1, item
        assert t.count("PACS / bank checklist") == 1
    from pypdf import PdfReader
    import io
    assert len(PdfReader(io.BytesIO(build_mh_packet(mh()).pdf)).pages) <= 2


def test_deceased_never_a_heir_row():
    from hissa_packets.revenue import _tree_rows
    rows = _tree_rows(ka().tree)
    assert [r[0] for r in rows] == ["Lakshmi"]
    assert all(r[1].lower() != "deceased" for r in rows)
    t = " ".join(pdf_text(build_ka_packet(ka()).pdf).split())
    assert t.count("deceased deceased") == 0
    m = build_mh_packet(mh())
    t = pdf_text(m.pdf)
    assert t.index("Deceased") < t.index("Heir list (names and relations only)")
    assert t.index("Deceased\n") < t.index("Ram Patil")
