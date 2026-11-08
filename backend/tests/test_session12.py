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
        say=lines.append)
    assert {"migrant_heir", "daughter_not_listed"} <= set(res["stall_codes"])
    assert res["verdicts"] == ["rejected", "rejected", "accepted"]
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
    assert card["value"]["grade"] == "ABSTAIN"  # no area on any record -> no value shown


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
    assert anon.post("/lendability/card", json={}).status_code == 422  # packets router mounted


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
