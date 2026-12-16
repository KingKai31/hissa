"""Output layers over HTTP: the default pack and packet carry no figure; the gated figure needs all facts."""
import base64
import dataclasses
import io
import re

import banned_words
import pypdf
import pytest

from app.domain import wording
from app.domain.share_gate import GateFacts, Precondition
from app.main import app
from app.output import external_gate_facts, get_clock

FRACTION = re.compile(r"(?<![\d/])(?!7\s*/\s*12(?![\d/]))\d+\s*/\s*\d+|\d+\s*%")  # 7/12 is a land record name
OWNED_BY_OTHER_STREAMS = [f.name for f in dataclasses.fields(GateFacts)
                          if f.name not in ("engine_result_computed", "requester_authorised")]


def _family(client, state="MH"):
    parcel = dict(state=state, district="Pune", taluka="Haveli", village="Uruli", survey_no="12", hissa_no="3A")
    cid = client.post("/cases", json={"parcel": parcel}).json()["id"]

    def add(**kw):
        r = client.post(f"/cases/{cid}/persons", json=kw)
        assert r.status_code == 201, r.text
        return r.json()

    d = add(name="Shivaji Patil", relation="owner", role="deceased")
    client.put(f"/cases/{cid}/persons/{d['id']}/profile", json={"gender": "M", "alive": False,
                                                                    "death_date": "2014-03-12"})
    add(name="Ramesh Patil", relation="son")
    add(name="Sunita Patil", relation="daughter")
    client.post(f"/cases/{cid}/documents", json={"type": "7/12", "sha256": "a" * 64, "source": "t",
                                                 "meta": {"record": {"property_type": "separate"}}})
    return cid


@pytest.fixture
def facts():
    state: dict = {}
    app.dependency_overrides[external_gate_facts] = lambda: state
    yield state
    app.dependency_overrides.pop(external_gate_facts, None)
    app.dependency_overrides.pop(get_clock, None)


def _pdf_text(b64: str) -> str:
    return "\n".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(base64.b64decode(b64))).pages)


def test_packet_response_body_has_no_figure(client):
    cid = _family(client)
    r = client.post(f"/cases/{cid}/packet")
    assert r.status_code == 201, r.text
    # the serialised response body, not an internal object; the base64 PDFs are decoded and scanned below
    body = re.sub(r'"pdf_b64":"[^"]*"', '"pdf_b64":""', r.text)
    assert not FRACTION.search(body)
    assert not re.search(r"share|figure|portion", body.replace(wording.NO_FIGURE_NOTE, ""), re.IGNORECASE)
    for part in ("revenue", "family_view"):
        text = _pdf_text(r.json()[part]["pdf_b64"])
        assert not FRACTION.search(text), part
        if part == "family_view":  # the revenue packet's PACS checklist names a co-operative society share
            assert "share" not in text.lower()
    assert banned_words.scan_serialised(r.json()["pack"]) == []


def test_default_pack_body_has_no_figure_and_carries_card_and_banner(client):
    cid = _family(client)
    client.post(f"/cases/{cid}/documents", json={"type": "ferfar", "sha256": "b" * 64, "source": "t", "meta": {
        "negative_searches": [{"register": "the mutation register", "searched_on": "2026-12-10"}]}})
    r = client.get(f"/cases/{cid}/pack")
    assert r.status_code == 200
    assert not FRACTION.search(r.text) and "share" not in r.text.lower()
    j = r.json()
    assert len(j["evidence_card"]) == 3 and j["mutation_banner"]["quotes"]
    assert j["negative_searches"] == ["searched the mutation register on 2026-12-10; no entry found"]
    assert j["record_check"] == "Post-mutation record check"
    assert banned_words.scan_serialised(j) == []


def test_malformed_negative_search_is_refused_not_skipped(client):
    cid = _family(client)
    client.post(f"/cases/{cid}/documents", json={"type": "ferfar", "sha256": "b" * 64, "source": "t",
                                                 "meta": {"negative_searches": [{"register": "r"}]}})
    r = client.get(f"/cases/{cid}/pack")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "bad_negative_search"


def test_issued_pack_goes_stale_when_evidence_arrives_and_is_superseded_by_a_newer_pack(client):
    cid = _family(client)
    first = client.post(f"/cases/{cid}/packet").json()["family_view"]["packet_id"]
    assert client.get(f"/cases/{cid}/pack", params={"packet_id": first}).json()["stale"] is False
    client.post(f"/cases/{cid}/documents", json={"type": "death_cert", "sha256": "c" * 64, "source": "t"})
    stale = client.get(f"/cases/{cid}/pack", params={"packet_id": first}).json()
    assert stale["stale"] is True and stale["standing_notes"]
    second = client.post(f"/cases/{cid}/packet").json()["family_view"]["packet_id"]
    old = client.get(f"/cases/{cid}/pack", params={"packet_id": first}).json()
    assert old["superseded_by"] == second and client.get(f"/cases/{cid}/pack").json()["superseded_by"] is None


def test_gate_is_closed_by_default_and_names_every_unmet_precondition(client):
    cid = _family(client)
    r = client.get(f"/cases/{cid}/gated-figure")
    j = r.json()
    assert j["available"] is False and "figures" not in j
    assert {u["code"] for u in j["unmet"]} >= {"GATE_" + n.upper() for n in OWNED_BY_OTHER_STREAMS}
    assert not FRACTION.search(r.text)
    assert banned_words.scan_serialised(j) == []


def test_gate_opens_only_with_every_precondition(client, facts):
    cid = _family(client)
    facts.update({n: True for n in OWNED_BY_OTHER_STREAMS})
    j = client.get(f"/cases/{cid}/gated-figure").json()
    assert j["available"] is True and j["unmet"] == []
    assert sorted(f["fraction"] for f in j["figures"]) == ["1/2", "1/2"]
    assert banned_words.scan_serialised(j) == []


@pytest.mark.parametrize("name", OWNED_BY_OTHER_STREAMS)
def test_each_missing_precondition_alone_withholds_the_figure(client, facts, name):
    cid = _family(client)
    facts.update({n: True for n in OWNED_BY_OTHER_STREAMS})
    facts[name] = False
    r = client.get(f"/cases/{cid}/gated-figure")
    j = r.json()
    assert j["available"] is False and "figures" not in j and not FRACTION.search(r.text)
    assert [u["code"] for u in j["unmet"]] == ["GATE_" + name.upper()]


def test_incomplete_case_withholds_the_figure_with_engine_precondition_unmet(client, facts):
    cid = client.post("/cases", json={"parcel": dict(state="MH", district="d", taluka="t", village="v",
                                                     survey_no="1", hissa_no="1")}).json()["id"]
    facts.update({n: True for n in OWNED_BY_OTHER_STREAMS})
    j = client.get(f"/cases/{cid}/gated-figure").json()
    assert j["available"] is False
    assert [u["code"] for u in j["unmet"]] == [Precondition.ENGINE_RESULT_COMPUTED.value]


def test_lender_key_cannot_reach_the_gated_figure(anon):
    from tests.conftest import new_case
    from tests.test_session12 import _lender_client
    cid = str(new_case())
    assert _lender_client().get(f"/cases/{cid}/gated-figure").status_code == 403
    assert anon.get(f"/cases/{cid}/gated-figure").status_code == 401


def test_another_operators_case_is_not_visible(client):
    from tests.conftest import client_for, make_operator
    cid = _family(client)
    other = client_for(make_operator("B"))
    assert other.get(f"/cases/{cid}/pack").status_code == 404
    assert other.get(f"/cases/{cid}/gated-figure").status_code == 404


def test_rules_engine_figures_reach_no_family_facing_surface(client, facts, monkeypatch):
    """Every compute() result is tagged with a marker figure; it may surface only through the gated route."""
    import sys
    from fractions import Fraction

    import hissa_rules

    marker_fraction, marker_text = Fraction(7, 19), "MARKER-LEAK-9137"
    original = hissa_rules.compute

    def tagged(*a, **k):
        r = original(*a, **k)
        return r.model_copy(update={"shares": [s.model_copy(update={"share": marker_fraction,
                                                                    "explanation": marker_text}) for s in r.shares]})

    for mod in list(sys.modules.values()):
        if getattr(mod, "compute", None) is original:
            monkeypatch.setattr(mod, "compute", tagged)
    cid = _family(client)
    packet = client.post(f"/cases/{cid}/packet")
    assert packet.status_code == 201
    bare = re.sub(r'"pdf_b64":"[^"]*"', '"pdf_b64":""', packet.text)
    surfaces = [bare, client.get(f"/cases/{cid}/pack").text, client.get(f"/cases/{cid}").text,
                client.get(f"/cases/{cid}/analysis").text,
                _pdf_text(packet.json()["revenue"]["pdf_b64"]), _pdf_text(packet.json()["family_view"]["pdf_b64"])]
    for s in surfaces:
        assert "7/19" not in s and marker_text not in s
    facts.update({n: True for n in OWNED_BY_OTHER_STREAMS})  # control: the marker does surface through the gate
    assert "7/19" in client.get(f"/cases/{cid}/gated-figure").text
