"""Lifecycle endpoints over HTTP: new core alongside the legacy machine, stable error envelope, real gate facts."""
import dataclasses
import json
import re
import uuid
from datetime import date, timedelta

import pytest

from app import lifecycle_wiring
from app.domain.periods import PeriodKey
from app.domain.share_gate import Precondition
from app.interface.errors import INTERNAL_ERROR_CODE
from app.main import app
from app.output import get_clock
from tests.conftest import CTX, PARCEL, client_for, make_operator

ROUTE = {"state": "Karnataka", "land_class": "AGRICULTURAL", "personal_law": "HINDU",
         "tribal_status": "NOT_SCHEDULED_TRIBE", "sixth_schedule": "NO"}
TRACEBACK = re.compile(r"Traceback|File \"|SELECT |\.py\b")
FIXED_TODAY = date(2026, 3, 1)


class FixedClock:
    def __init__(self, day: date) -> None:
        self.day = day

    def now(self):
        from datetime import UTC, datetime
        return datetime(self.day.year, self.day.month, self.day.day, 12, tzinfo=UTC)


class StubPeriods:
    def get(self, jurisdiction, key):
        return {PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS: 30, PeriodKey.APPEAL_DAYS: 60}[key]


@pytest.fixture
def clock():
    c = FixedClock(FIXED_TODAY)
    app.dependency_overrides[get_clock] = lambda: c
    yield c
    app.dependency_overrides.pop(get_clock, None)


@pytest.fixture
def fixture_periods(monkeypatch):
    real = lifecycle_wiring.legal_context()
    monkeypatch.setattr(lifecycle_wiring, "legal_context",
                        lambda: dataclasses.replace(real, periods=StubPeriods()))


def _case(client):
    cid = client.post("/cases", json={"parcel": PARCEL}).json()["id"]
    ids = {}
    for key, kw in {"dead": dict(name="Shivaji Patil", relation="owner", role="deceased"),
                    "h1": dict(name="Ramesh Patil", relation="son"),
                    "h2": dict(name="Sunita Patil", relation="daughter")}.items():
        r = client.post(f"/cases/{cid}/persons", json=kw)
        assert r.status_code == 201, r.text
        ids[key] = r.json()["id"]
    return cid, ids


def _to_heir_graph(client, cid, ids):
    base = f"/cases/{cid}/lifecycle"
    assert client.put(f"{base}/route-facts", json=ROUTE).status_code == 200
    r = client.post(f"{base}/deaths", json={"person_id": ids["dead"], "alleged": {"earliest": "2010-05-01"}})
    assert r.status_code == 200, r.text
    r = client.patch(f"{base}/facts", json={"heir_ids": [ids["h1"], ids["h2"]], "in_heir_graph": [ids["dead"]]})
    assert r.status_code == 200, r.text
    return client.post(f"{base}/advance")


def _error(r, status, code):
    assert r.status_code == status, r.text
    e = r.json()["error"]
    assert e["code"] == code and e["reason"] and e["correlation_id"] == r.headers["X-Correlation-ID"]
    assert not TRACEBACK.search(r.text)
    return e


def test_new_endpoints_drive_the_core_and_leave_legacy_state_alone(client) -> None:
    cid, ids = _case(client)
    before = client.get(f"/cases/{cid}").json()
    r = _to_heir_graph(client, cid, ids)
    assert r.status_code == 200 and r.json()["phase"] == "heir_graph"
    assert r.json()["deaths"][0]["module_id"] == "ka.hsa_intestate.post_2005"
    after = client.get(f"/cases/{cid}").json()
    assert after["state"] == before["state"] and after["version"] == before["version"]
    assert client.get(f"/cases/{cid}/lifecycle").json()["phase"] == "heir_graph"  # persisted


def test_empty_periods_suspend_cleanly_with_a_readable_reason(client) -> None:
    cid, ids = _case(client)
    assert json.loads(lifecycle_wiring.LEGAL_DIR.joinpath("periods.json").read_text()) == {"periods": []}
    _to_heir_graph(client, cid, ids)  # intake -> heir_graph needs no period
    state = client.get(f"/cases/{cid}/lifecycle").json()
    assert state["phase"] == "heir_graph" and state["next_step"]["refusal"]["code"] == "PERIOD_NOT_CONFIGURED"
    e = _error(client.post(f"/cases/{cid}/lifecycle/advance"), 409, "PERIOD_NOT_CONFIGURED")
    assert e["rests_on"] and e["resolving_document"]
    assert state["next_step"]["refusal"]["resolving_document"] == e["resolving_document"]
    assert "notice_objection_window_days" in e["detail"] and "Karnataka" in e["detail"]
    assert client.get(f"/cases/{cid}/lifecycle").json()["phase"] == "heir_graph"


def test_full_path_and_gate_facts_reach_the_gated_figure(client, clock, fixture_periods) -> None:
    cid, ids = _case(client)
    base = f"/cases/{cid}/lifecycle"
    _to_heir_graph(client, cid, ids)
    assert client.post(f"{base}/advance").json()["phase"] == "notice"
    unmet = {u["code"] for u in client.get(f"/cases/{cid}/gated-figure").json()["unmet"]}
    assert {Precondition.NO_OPEN_SUSPEND_OR_REFUSAL.value, Precondition.NOTICE_SERVED_NO_OBJECTION.value} <= unmet
    for h in ("h1", "h2"):
        r = client.post(f"{base}/notices", json={"heir_id": ids[h], "served_on": FIXED_TODAY.isoformat(),
                                                 "mode": "personal"})
        assert r.status_code == 200, r.text
    assert client.post(f"{base}/advance").json()["phase"] == "packet_ready"
    clock.day = FIXED_TODAY + timedelta(days=31)
    unmet = {u["code"] for u in client.get(f"/cases/{cid}/gated-figure").json()["unmet"]}
    assert Precondition.NO_OPEN_SUSPEND_OR_REFUSAL.value not in unmet
    assert Precondition.NOTICE_SERVED_NO_OBJECTION.value not in unmet
    assert Precondition.RULE_PACK_SIGNED_OFF.value in unmet  # other streams' facts stay unmet


def test_gate_facts_unmet_for_a_case_never_driven_and_with_shipped_periods(client) -> None:
    cid, ids = _case(client)
    unmet = {u["code"] for u in client.get(f"/cases/{cid}/gated-figure").json()["unmet"]}
    assert {"GATE_NO_OPEN_SUSPEND_OR_REFUSAL", "GATE_NOTICE_SERVED_NO_OBJECTION"} <= unmet
    _to_heir_graph(client, cid, ids)
    unmet = {u["code"] for u in client.get(f"/cases/{cid}/gated-figure").json()["unmet"]}
    assert "GATE_NOTICE_SERVED_NO_OBJECTION" in unmet


def test_lifecycle_pack_returns_default_pack_with_pause_reason(client) -> None:
    cid, ids = _case(client)
    client.put(f"/cases/{cid}/lifecycle/route-facts", json=ROUTE)
    client.post(f"/cases/{cid}/lifecycle/deaths", json={"person_id": ids["dead"]})
    body = client.get(f"/cases/{cid}/lifecycle/pack").json()
    assert "awaiting_death_date" in {s["code"] for s in body["lifecycle"]["open_suspends"]}
    assert "build_pack" in body["lifecycle"]["blocked_actions"]
    assert not re.search(r"\d+\s*/\s*\d+|\d+\s*%", json.dumps(body["pack"]).replace("7/12", ""))


def test_refusals_and_validation_use_the_envelope(client) -> None:
    cid, ids = _case(client)
    base = f"/cases/{cid}/lifecycle"
    client.post(f"{base}/withdraw", json={"reason": "family chose to stop"})
    _error(client.post(f"{base}/advance"), 409, "CASE_TERMINAL")
    _error(client.post(f"{base}/withdraw", json={"reason": ""}), 422, "INVALID_REQUEST")
    _error(client.put(f"{base}/route-facts", json={**ROUTE, "extra": 1}), 422, "INVALID_REQUEST")
    cid2, ids2 = _case(client)
    _error(client.post(f"/cases/{cid2}/lifecycle/deaths", json={"person_id": str(uuid.uuid4())}), 422,
           "PERSON_NOT_IN_CASE")
    _error(client.post(f"/cases/{cid2}/lifecycle/notices",
                       json={"heir_id": ids2["h1"], "served_on": "2026-01-01", "mode": "personal"}), 422,
           "PERSON_NOT_IN_CASE")


def test_unrecognised_service_mode_is_a_refusal(client) -> None:
    cid, ids = _case(client)
    base = f"/cases/{cid}/lifecycle"
    client.patch(f"{base}/facts", json={"heir_ids": [ids["h1"]]})
    _error(client.post(f"{base}/notices", json={"heir_id": ids["h1"], "served_on": "2026-01-01", "mode": "owl"}),
           422, "UNRECOGNISED_SERVICE_MODE")


def test_another_operators_case_is_not_found(client) -> None:
    cid, ids = _case(client)
    other = client_for(make_operator("B"))
    _error(other.get(f"/cases/{cid}/lifecycle"), 404, "CASE_NOT_FOUND")
    _error(other.post(f"/cases/{cid}/lifecycle/advance"), 404, "CASE_NOT_FOUND")
    _error(other.put(f"/cases/{cid}/lifecycle/route-facts", json=ROUTE), 404, "CASE_NOT_FOUND")
    assert CTX["op_a"]["id"] != make_operator("C")["id"]


def test_unauthenticated_is_rejected(anon) -> None:
    assert anon.get(f"/cases/{uuid.uuid4()}/lifecycle").status_code in (401, 403)


def test_unexpected_exception_is_code_reason_and_id_only(client, monkeypatch, caplog) -> None:
    from app.application.case_lifecycle import CaseLifecycleService

    def boom(self, case_id):
        raise RuntimeError("SELECT secret FROM /srv/app/x.py")
    monkeypatch.setattr(CaseLifecycleService, "state", boom)
    cid, _ = _case(client)
    from fastapi.testclient import TestClient
    c = TestClient(app, headers=client.headers, raise_server_exceptions=False)
    _error(c.get(f"/cases/{cid}/lifecycle"), 500, INTERNAL_ERROR_CODE)
    assert "secret" not in c.get(f"/cases/{cid}/lifecycle").text


def test_corrupt_stored_state_is_internal_not_a_traceback(client, session) -> None:
    from fastapi.testclient import TestClient
    from sqlalchemy import text
    cid, _ = _case(client)
    from app.db import get_engine
    with get_engine().begin() as c:
        c.execute(text("update cases set lifecycle = cast(:v as jsonb) where id = :i"), {"v": '{"v": 9}', "i": cid})
    c = TestClient(app, headers=client.headers, raise_server_exceptions=False)
    _error(c.get(f"/cases/{cid}/lifecycle"), 500, INTERNAL_ERROR_CODE)


def test_legacy_endpoints_still_answer(client) -> None:
    cid, _ = _case(client)
    assert client.get(f"/cases/{cid}").status_code == 200
    assert client.get(f"/cases/{cid}/pack").status_code == 200
    assert client.get(f"/cases/{cid}/events").status_code == 200


def test_every_refusal_envelope_has_both_basis_keys_even_when_null(client) -> None:
    cid, _ = _case(client)
    client.post(f"/cases/{cid}/lifecycle/withdraw", json={"reason": "family chose to stop"})
    e = _error(client.post(f"/cases/{cid}/lifecycle/advance"), 409, "CASE_TERMINAL")
    assert "rests_on" in e and "resolving_document" in e


def test_case_list_is_scoped_to_the_operator(client) -> None:
    cid, ids = _case(client)
    other = client_for(make_operator("B"))
    other_cid = other.post("/cases", json={"parcel": PARCEL}).json()["id"]
    rows = client.get("/cases").json()
    assert [r["id"] for r in rows] == [cid]
    assert rows[0]["started"] is False and rows[0]["lifecycle_state"] is None
    client.put(f"/cases/{cid}/lifecycle/route-facts", json=ROUTE)
    client.post(f"/cases/{cid}/lifecycle/deaths", json={"person_id": ids["dead"]})
    row = client.get("/cases").json()[0]
    assert row["jurisdiction"] == "Karnataka" and row["lifecycle_state"] == "intake" and row["anything_open"] is True
    assert [r["id"] for r in other.get("/cases").json()] == [other_cid]
    assert client.get("/cases?limit=0").status_code == 422
