import threading
import uuid

import pytest
from sqlalchemy import text

from app.audit import verify_chain
from app.db import get_engine, get_sessionmaker
from app.models import Consent, ConsentStatus, Event, Outbox, Person, PersonRole
from app.services import StaleVersion, transition
from app.statemachine import State
from tests.conftest import PARCEL, new_case, seed_ready_for_packet


def post_t(client, cid, to, key, ver, payload=None):
    return client.post(f"/cases/{cid}/transitions", json={
        "to_state": to, "idempotency_key": key, "expected_version": ver, "payload": payload or {}})


def test_create_and_get(client):
    r = client.post("/cases", json={"parcel": PARCEL})
    assert r.status_code == 201
    body = r.json()
    assert body["state"] == "DRAFT" and body["version"] == 0
    assert client.get(f"/cases/{body['id']}").json() == body
    assert client.get(f"/cases/{uuid.uuid4()}").status_code == 404
    assert client.post("/cases", json={"parcel": {**PARCEL, "state": "TN"}}).status_code == 422


def test_full_walk_events_and_outbox(client):
    cid = new_case()
    seed_ready_for_packet(cid)
    steps = ["INTAKE", "HEIR_GRAPH", "REACH", "SAMVAD", "PACKET_READY", "HANDED_OVER", "NOTICE_PERIOD"]
    for v, to in enumerate(steps):
        r = post_t(client, cid, to, f"k{v}", v)
        assert r.status_code == 200, r.text
    r = post_t(client, cid, "CERTIFIED", "kc", 7, {"certificate_ref": "C-9"})
    assert r.json()["state"] == "CERTIFIED" and r.json()["version"] == 8
    ev = client.get(f"/cases/{cid}/events").json()
    assert [e["seq"] for e in ev] == list(range(1, 10))
    with get_sessionmaker().begin() as s:
        assert s.query(Outbox).count() == 9
        assert verify_chain(s, cid) is None


def test_invalid_and_guard_422_and_atomic(client):
    cid = new_case()
    assert post_t(client, cid, "SAMVAD", "a", 0).status_code == 422
    assert post_t(client, cid, "INTAKE", "b", 0).status_code == 200
    assert post_t(client, cid, "HEIR_GRAPH", "c", 1).status_code == 422  # no documents
    with get_sessionmaker().begin() as s:
        assert s.query(Event).filter_by(case_id=cid).count() == 2  # created + INTAKE only
        assert s.query(Outbox).count() == 2
    assert post_t(client, uuid.uuid4(), "INTAKE", "z", 0).status_code == 404


def test_pending_or_missing_consent_blocks_packet_ready(client):
    cid = new_case()
    seed_ready_for_packet(cid, consent=ConsentStatus.pending)
    for v, to in enumerate(["INTAKE", "HEIR_GRAPH", "REACH", "SAMVAD"]):
        assert post_t(client, cid, to, f"k{v}", v).status_code == 200
    assert post_t(client, cid, "PACKET_READY", "p", 4).status_code == 422
    with get_sessionmaker().begin() as s:  # explicit 'undetermined' route unblocks
        for c in s.query(Consent):
            c.status = ConsentStatus.undetermined
    assert post_t(client, cid, "PACKET_READY", "p2", 4).status_code == 200
    cid2 = new_case()  # revoked consent never satisfies the guard
    seed_ready_for_packet(cid2, consent=ConsentStatus.revoked)
    for v, to in enumerate(["INTAKE", "HEIR_GRAPH", "REACH", "SAMVAD"]):
        assert post_t(client, cid2, to, f"r{v}", v).status_code == 200
    assert post_t(client, cid2, "PACKET_READY", "rp", 4).status_code == 422


def test_stale_version_409(client):
    cid = new_case()
    assert post_t(client, cid, "INTAKE", "a", 0).status_code == 200
    r = post_t(client, cid, "ABANDONED", "b", 0, {"reason": "r"})
    assert r.status_code == 409 and r.json()["detail"]["current_version"] == 1
    assert post_t(client, cid, "ABANDONED", "b", 1, {"reason": "r"}).status_code == 200


def test_idempotent_replay(client):
    cid = new_case()
    r1 = post_t(client, cid, "INTAKE", "same", 0)
    r2 = post_t(client, cid, "INTAKE", "same", 0)
    r3 = post_t(client, cid, "INTAKE", "same", 0)  # replay even though version moved on
    assert r1.status_code == r2.status_code == r3.status_code == 200
    assert r1.json() == r2.json() == r3.json() == {"case_id": str(cid), "state": "INTAKE", "version": 1}
    assert len(client.get(f"/cases/{cid}/events").json()) == 2
    # same key, different request -> rejected, not silently replayed
    assert post_t(client, cid, "ABANDONED", "same", 0, {"reason": "r"}).status_code == 422


def test_concurrent_transitions_one_wins():
    cid = new_case()
    n = 8
    barrier = threading.Barrier(n)
    results = []

    def worker(i):
        barrier.wait()
        try:
            with get_sessionmaker().begin() as s:
                results.append(transition(s, cid, State.INTAKE, f"key{i}", 0))
        except StaleVersion:
            results.append("stale")

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sum(r != "stale" for r in results) == 1 and results.count("stale") == n - 1
    with get_sessionmaker().begin() as s:
        assert s.query(Event).filter_by(case_id=cid).count() == 2
        assert verify_chain(s, cid) is None


def test_concurrent_same_key_single_event():
    cid = new_case()
    n = 6
    barrier = threading.Barrier(n)
    results = []

    def worker():
        barrier.wait()
        with get_sessionmaker().begin() as s:
            results.append(transition(s, cid, State.INTAKE, "dup", 0))

    ts = [threading.Thread(target=worker) for _ in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(set(results)) == 1 and len(results) == n
    with get_sessionmaker().begin() as s:
        assert s.query(Event).filter_by(case_id=cid).count() == 2


def test_audit_chain_detects_tamper(client):
    cid = new_case()
    post_t(client, cid, "INTAKE", "a", 0)
    post_t(client, cid, "ABANDONED", "b", 1, {"reason": "r"})
    with get_sessionmaker().begin() as s:
        assert verify_chain(s, cid) is None
    # trigger blocks ordinary mutation
    with pytest.raises(Exception, match="append-only"):
        with get_engine().begin() as c:
            c.execute(text("update events set actor='evil' where seq=2"))
    # a privileged attacker disables the trigger and tampers
    with get_engine().begin() as c:
        c.execute(text("alter table events disable trigger events_no_mutation"))
        c.execute(text("update events set actor='evil' where seq=2 and case_id=:c"), {"c": cid})
        c.execute(text("alter table events enable trigger events_no_mutation"))
    with get_sessionmaker().begin() as s:
        assert verify_chain(s, cid) == 2
    # also detects a deleted middle row (seq gap)
    cid2 = new_case()
    post_t(client, cid2, "INTAKE", "a", 0)
    post_t(client, cid2, "ABANDONED", "b", 1, {"reason": "r"})
    with get_engine().begin() as c:
        c.execute(text("alter table events disable trigger events_no_mutation"))
        c.execute(text("delete from outbox where event_id in (select id from events where case_id=:c and seq=2)"), {"c": cid2})
        c.execute(text("delete from events where case_id=:c and seq=2"), {"c": cid2})
        c.execute(text("alter table events enable trigger events_no_mutation"))
    with get_sessionmaker().begin() as s:
        assert verify_chain(s, cid2) == 3


def test_encrypted_fields_unreadable_in_raw_sql():
    cid = new_case()
    with get_sessionmaker().begin() as s:
        s.add(Person(case_id=cid, role=PersonRole.heir, name_enc="Sitabai Kamble"))
    with get_engine().connect() as c:
        raw = c.execute(text("select name_enc from persons")).scalar_one()
    assert "Sitabai" not in raw and raw.startswith("gAAAA")
    with get_sessionmaker().begin() as s:
        assert s.query(Person).one().name_enc == "Sitabai Kamble"  # round-trips via ORM


def test_no_aadhaar_or_otp_columns():
    with get_engine().connect() as c:
        cols = {r[0].lower() for r in c.execute(text(
            "select column_name from information_schema.columns where table_schema='public'"))}
    assert not any("aadhaar" in x or "aadhar" in x or "otp" in x for x in cols)
