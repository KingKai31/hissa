"""GET documents and defects: shapes, signature states, unaccepted marking and operator scoping."""
import uuid
from datetime import UTC, datetime

import pytest

from app.db import get_sessionmaker
from app.models import StallCode, StallCodeRow
from ci.banned_words import scan_serialised
from tests.conftest import PARCEL, client_for, make_operator

OK = {"present": True, "intact": True, "valid": True, "trusted": True}


def _case(client, gender_relation="daughter", dated=True):
    cid = client.post("/cases", json={"parcel": PARCEL}).json()["id"]
    dead = client.post(f"/cases/{cid}/persons",
                       json={"name": "Shivaji Patil", "relation": "father", "role": "deceased"})
    assert dead.status_code == 201, dead.text
    r = client.post(f"/cases/{cid}/persons", json={"name": "Sunita Patil", "relation": gender_relation})
    assert r.status_code == 201, r.text
    if dated:
        from sqlalchemy import text

        from app.db import get_engine
        with get_engine().begin() as c:
            c.execute(text("update persons set death_date = '2020-01-01' where id = :i"), {"i": dead.json()["id"]})
    return cid


def _doc(client, cid, meta):
    r = client.post(f"/cases/{cid}/documents",
                    json={"type": "7/12", "sha256": "a" * 64, "source": "synthetic", "meta": meta})
    assert r.status_code == 201, r.text


@pytest.mark.parametrize(("sig", "state", "basis"), [
    (None, "unverified", "nothing_recorded"),
    ({"present": False}, "not_present", "reported_at_upload"),
    (OK, "valid", "reported_at_upload"),
    ({**OK, "trusted": False}, "unverified", "reported_at_upload"),
    ({**OK, "intact": False}, "invalid", "reported_at_upload"),
    ({"present": True, "error": "ValueError: x"}, "unverified", "reported_at_upload"),
])
def test_signature_states(client, sig, state, basis) -> None:
    cid = _case(client)
    _doc(client, cid, None if sig is None else {"signature": sig})
    d = client.get(f"/cases/{cid}/documents").json()["documents"][0]
    assert (d["signature_state"], d["signature_basis"]) == (state, basis)


def test_read_values_are_marked_not_accepted(client) -> None:
    cid = _case(client)
    _doc(client, cid, {"record": {"owners": ["Shivaji Patil"], "listed_heirs": [], "unknown": "x"}})
    body = client.get(f"/cases/{cid}/documents").json()
    assert body["documents"][0]["unaccepted_proposals"] == [
        {"field": "recorded_names", "proposed_value": ["Shivaji Patil"], "accepted": False}]
    assert not scan_serialised(body)


def test_defects_open_with_evidence_then_recorded_settled(client) -> None:
    cid = _case(client)
    body = client.get(f"/cases/{cid}/defects").json()
    assert body["assessed"] is True and body["not_assessed"] is None
    d = {x["code"]: x for x in body["defects"]}["daughter_not_listed"]
    assert (d["status"], d["evidence_count"], d["settled_at"]) == ("open", 1, None) and d["reason"]
    with get_sessionmaker().begin() as s:
        s.add(StallCodeRow(case_id=uuid.UUID(cid), code=StallCode.tenure_flag, resolved_at=datetime.now(UTC)))
    body = client.get(f"/cases/{cid}/defects").json()
    t = {x["code"]: x for x in body["defects"]}["tenure_flag"]
    assert (t["status"], t["evidence_count"]) == ("settled", 0) and t["settled_at"]
    assert not scan_serialised([x["reason"] for x in body["defects"]])


def test_incomplete_case_says_not_assessed(client) -> None:
    cid = _case(client, dated=False)
    body = client.get(f"/cases/{cid}/defects").json()
    assert body["assessed"] is False and body["defects"] == []
    assert body["not_assessed"]["code"] == "CASE_DETAILS_INCOMPLETE"
    assert not scan_serialised(body)


@pytest.mark.parametrize("leaf", ["documents", "defects"])
def test_scoping_and_error_envelope(client, anon, leaf) -> None:
    cid = _case(client)
    _doc(client, cid, None)
    other = client_for(make_operator("B"))
    for r, status, code in ((other.get(f"/cases/{cid}/{leaf}"), 404, "CASE_NOT_FOUND"),
                            (client.get(f"/cases/{uuid.uuid4()}/{leaf}"), 404, "CASE_NOT_FOUND"),
                            (client.get(f"/cases/not-a-uuid/{leaf}"), 422, "INVALID_REQUEST")):
        e = r.json()["error"]
        assert (r.status_code, e["code"]) == (status, code)
        assert e["reason"] and e["correlation_id"] == r.headers["X-Correlation-ID"]
    assert anon.get(f"/cases/{cid}/{leaf}").status_code in (401, 403)
