"""Session 12: end-to-end demo flow, wiring routes, outbox dispatcher, voice mount."""
import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, text

from app import outbox
from app.audit import verify_chain
from app.db import get_sessionmaker
from app.models import Outbox, Packet
from tests.conftest import CTX, new_case

ROOT = Path(__file__).resolve().parents[2]


def _demo():
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("demo_seed", ROOT / "scripts" / "demo_seed.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Lender:
    """Lender client that is granted access (by the case's operator) before each card read."""

    def __init__(self, operator_client=None):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.security import create_operator
        with get_sessionmaker().begin() as s:
            op, key = create_operator(s, "L", role="lender")
        self.id, self.op = op.id, operator_client
        self._c = TestClient(app, headers={"X-API-Key": key})

    def get(self, url, **kw):
        if self.op is not None and url.endswith("/lendability"):
            cid = url.split("/")[2]
            r = self.op.post(f"/cases/{cid}/access", json={"lender_id": str(self.id)})
            assert r.status_code in (200, 201), r.text
        return self._c.get(url, **kw)

    def __getattr__(self, name):
        return getattr(self._c, name)


def _lender_client(operator_client=None):
    return _Lender(operator_client)


VALUE_KEYS = {"value", "value_data_source", "p10", "grade", "lender_p10"}


def _has_value(o) -> bool:
    if isinstance(o, dict):
        return any(k in VALUE_KEYS or _has_value(v) for k, v in o.items())
    return isinstance(o, list) and any(_has_value(v) for v in o)


def test_lender_sees_value_operator_does_not(client, tmp_path, monkeypatch):
    vdir = tmp_path / "val"
    _demo().write_demo_valuation(vdir)
    monkeypatch.setenv("VALUATION_DATA_DIR", str(vdir))
    r = client.post("/cases", json={"parcel": dict(state="MH", district="Solapur", taluka="Akkalkot",
                                                   village="Hannur", survey_no="118", hissa_no="2")})
    cid = r.json()["id"]
    d = _person(client, cid, name="Shivaji Patil", relation="owner", role="deceased")
    client.put(f"/cases/{cid}/persons/{d['id']}/profile", json={"gender": "M", "alive": False, "death_date": "2014-03-12"})
    _person(client, cid, name="Ramesh Patil", relation="son")
    client.post(f"/cases/{cid}/documents", json={"type": "7/12", "sha256": "a" * 64, "source": "t",
                                                 "meta": {"area_ha": 1.8, "irrigated": True,
                                                          "record": {"property_type": "separate"}}})
    op = client.get(f"/cases/{cid}/lendability")
    assert op.status_code == 200 and not _has_value(op.json())
    assert {"title_status", "heir_status", "charges", "route_notes"} <= set(op.json())
    lender = _lender_client(client)
    lc = lender.get(f"/cases/{cid}/lendability")
    assert lc.status_code == 200 and lc.json()["value"]["grade"] in {"A", "B", "C"}
    assert lc.json()["value"]["lender_p10"] > 0 and lc.json()["title_status"] == op.json()["title_status"]


def test_lender_key_is_limited(client, anon):
    lender = _lender_client()
    cid = str(new_case())
    assert lender.get(f"/cases/{cid}").status_code == 403  # operator endpoints refuse lender keys
    assert lender.post("/cases", json={"parcel": dict(state="MH", district="d", taluka="t", village="v",
                                                      survey_no="1", hissa_no="1")}).status_code == 403
    assert lender.get("/metrics/women-retention").status_code == 403
    assert anon.get(f"/cases/{cid}/lendability").status_code == 401
    bad = anon.get(f"/cases/{cid}/lendability", headers={"X-API-Key": "hk_nope"})
    assert bad.status_code == 401
    assert lender.get("/cases/00000000-0000-0000-0000-000000000000/lendability").status_code == 404


def test_cli_creates_lender_key():
    import subprocess
    import os
    out = subprocess.run([sys.executable, "-m", "app.cli", "create-lender", "Bank X"], capture_output=True,
                         text=True, cwd=ROOT / "backend", env=os.environ.copy())
    assert out.returncode == 0 and "lender_id=" in out.stdout and "api_key=hk_" in out.stdout
    key = out.stdout.split("api_key=")[1].split()[0]
    from fastapi.testclient import TestClient
    from app.main import app
    cid = str(new_case())
    assert TestClient(app, headers={"X-API-Key": key}).get(f"/cases/{cid}/lendability").status_code == 404  # no grant


def test_end_to_end_demo(client, tmp_path, monkeypatch):
    demo = _demo()
    from app.main import app
    vdir = tmp_path / "val"
    demo.write_demo_valuation(vdir)
    monkeypatch.setenv("VALUATION_DATA_DIR", str(vdir))
    monkeypatch.setenv("HISSA_TRUST_ROOTS_DIR", "")  # restored on teardown; the demo sets its own
    hdr = {"X-API-Key": CTX["op_a"]["key"]}
    lines = []
    res = demo.run_demo(
        client, tmp_path / "out",
        lambda: httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", headers=hdr),
        say=lines.append, lender=_lender_client(client))
    assert {"migrant_heir", "daughter_not_listed"} <= set(res["stall_codes"])
    assert res["verdicts"] == ["rejected", "rejected"]  # no figure is released, so no proposal is confirmed
    assert [res[k]["title_status"] for k in ("card_red", "card_amber", "card_green")] == ["red", "amber", "green"]
    assert res["card_green"]["value"]["grade"] != "ABSTAIN" and res["card_green"]["value_data_source"] == "synthetic"
    assert len(res["packet"]["content_sha256"]) == 64 and res["packet"]["state"] == "MH"
    for f in ("ehakk_packet.pdf", "family_view.pdf", "lendability_red.pdf", "lendability_green.pdf"):
        assert (tmp_path / "out" / f).read_bytes()[:5] == b"%PDF-"
    # audit chain intact, packet rows exist, no value fields leaked to the operator API
    with get_sessionmaker().begin() as s:
        import uuid
        cid = uuid.UUID(res["case_id"])
        assert verify_chain(s, cid) is None
        # built twice (backend route + MCP packet_render), revenue packet + family view each time
        assert len(s.execute(select(Packet).where(Packet.case_id == cid)).scalars().all()) == 4
    case = client.get(f"/cases/{res['case_id']}").json()
    assert case["state"] == "CERTIFIED" and not any("p10" in k or "value" in k for k in case)


def _person(client, cid, **kw):
    r = client.post(f"/cases/{cid}/persons", json=kw)
    assert r.status_code == 201, r.text
    return r.json()


def test_packet_needs_complete_case(client):
    cid = str(new_case())
    r = client.post(f"/cases/{cid}/packet")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "deceased_missing"
    assert client.get(f"/cases/{cid}/analysis").status_code == 422
    assert client.get("/cases/00000000-0000-0000-0000-000000000000/lendability").status_code == 404


def test_ka_packet_and_undetermined_card(client):
    r = client.post("/cases", json={"parcel": dict(state="KA", district="Belagavi", taluka="Athani",
                                                   village="Testhalli", survey_no="12", hissa_no="3")})
    cid = r.json()["id"]
    d = _person(client, cid, name="Mallappa Hosamani", relation="owner", role="deceased")
    assert client.put(f"/cases/{cid}/persons/{d['id']}/profile",
                      json={"gender": "M", "alive": False, "death_date": "2018-05-01"}).status_code == 200
    _person(client, cid, name="Gangavva Hosamani", relation="widow")
    _person(client, cid, name="Basavaraj Hosamani", relation="son")
    p = client.post(f"/cases/{cid}/packet")
    assert p.status_code == 201, p.text
    assert p.json()["revenue"]["kind"] == "Pauti Khate (KA)"
    card = client.get(f"/cases/{cid}/lendability").json()
    assert card["title_status"] == "red" and card["state"] == "KA"
    assert "value" not in card  # operator view never carries value fields


def test_unknown_heir_gender_is_an_error_not_a_guess(client):
    cid = str(new_case())
    d = _person(client, cid, name="A Owner", relation="owner", role="deceased")
    client.put(f"/cases/{cid}/persons/{d['id']}/profile", json={"gender": "M", "alive": False, "death_date": "2015-01-01"})
    _person(client, cid, name="B Heir", relation="cousin")
    r = client.get(f"/cases/{cid}/analysis")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "heir_gender_unknown"


def test_voice_router_mounted_and_closed_by_default(anon):
    assert anon.get("/voice/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x",
                                                       "hub.challenge": "1"}).status_code == 403
    assert anon.post("/voice/whatsapp/webhook", content=b"{}",
                     headers={"x-hub-signature-256": "sha256=00"}).status_code == 403
    assert anon.get("/health").json() == {"ok": True}
    assert anon.post("/lendability/card", json={}).status_code == 404  # stateless value endpoint is not mounted


# ---- outbox -------------------------------------------------------------------------------------

def _rows():
    with get_sessionmaker().begin() as s:
        return [(o.id, o.attempts, o.delivered_at, o.next_attempt_at, o.last_error)
                for o in s.execute(select(Outbox).order_by(Outbox.id)).scalars()]


def test_outbox_delivers_with_secret_and_idempotency_key():
    new_case()
    seen = []
    c = httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(r), httpx.Response(200))[1]))
    n = len(_rows())
    assert n >= 1
    assert outbox.deliver_batch("http://lyzr/hook", "s3cret", client=c) == {"delivered": n, "failed": 0}
    assert seen[0].headers["x-webhook-secret"] == "s3cret"
    assert seen[0].headers["idempotency-key"] == f"outbox-{_rows()[0][0]}"
    assert all(r[2] is not None for r in _rows())
    assert outbox.deliver_batch("http://lyzr/hook", "s3cret", client=c) == {"delivered": 0, "failed": 0}  # idempotent


def test_outbox_retries_with_backoff_then_gives_up():
    new_case()
    state = {"fail": True, "calls": 0}

    def h(req):
        state["calls"] += 1
        return httpx.Response(500) if state["fail"] else httpx.Response(204)

    c = httpx.Client(transport=httpx.MockTransport(h))
    t0 = datetime.now(timezone.utc)
    r1 = outbox.deliver_batch("http://x", "s", client=c, now=t0)
    assert r1["failed"] >= 1 and r1["delivered"] == 0
    row = _rows()[0]
    assert row[1] == 1 and row[2] is None and row[4] == "http 500"
    assert row[3] >= t0 + timedelta(seconds=5)
    calls = state["calls"]
    assert outbox.deliver_batch("http://x", "s", client=c, now=t0 + timedelta(seconds=1)) == {"delivered": 0, "failed": 0}
    assert state["calls"] == calls  # not due yet
    state["fail"] = False
    ok = outbox.deliver_batch("http://x", "s", client=c, now=t0 + timedelta(minutes=5))
    assert ok["delivered"] >= 1 and _rows()[0][2] is not None
    assert outbox.backoff(1) == timedelta(seconds=5) and outbox.backoff(20) == timedelta(hours=1)


def test_outbox_network_error_and_max_attempts():
    new_case()

    def boom(req):
        raise httpx.ConnectError("down")

    c = httpx.Client(transport=httpx.MockTransport(boom))
    far = datetime.now(timezone.utc) + timedelta(days=30)
    for i in range(outbox.MAX_ATTEMPTS + 2):
        outbox.deliver_batch("http://x", "s", client=c, now=far + timedelta(days=i))
    row = _rows()[0]
    assert row[1] == outbox.MAX_ATTEMPTS and row[2] is None and row[4] == "ConnectError"


def test_outbox_disabled_without_url(monkeypatch):
    monkeypatch.setenv("LYZR_WEBHOOK_URL", "")
    new_case()
    outbox.main()  # returns immediately instead of looping
    assert all(r[2] is None for r in _rows())
    monkeypatch.setenv("LYZR_WEBHOOK_URL", "http://x")
    monkeypatch.delenv("LYZR_WEBHOOK_SECRET", raising=False)
    with pytest.raises(SystemExit):
        outbox.main()


def test_seeded_cases_are_complete_on_a_fresh_run(client):
    ids = _demo().seed_cases(client, say=lambda _: None)
    for cid in ids:
        death = client.get(f"/cases/{cid}/lifecycle").json()["deaths"][0]
        assert death["name"] and death["alleged"]["earliest"]
    pack = client.get(f"/cases/{ids[0]}/lifecycle/pack").json()["pack"]
    assert [q["source"].split(",")[0] for q in pack["mutation_banner"]["quotes"]] == [
        "Bhimabai Mahadeo Kambekar", "Karam Singh v. Amarjit Singh"]
    assert pack["negative_searches"] == [
        "searched Register of Mutations (synthetic) on 2025-12-01; no entry found"]
    assert all(r["started"] for r in client.get("/cases").json() if r["id"] in ids)
