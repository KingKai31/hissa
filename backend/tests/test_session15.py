"""Session 15: lender case sharing (case_access) and retention jobs."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select, text

from app import retention
from app.audit import verify_chain
from app.db import get_engine, get_sessionmaker
from app.models import ApiKey, Case, CaseAccess, Consent, Document, Event, Outbox, Person
from app.security import create_operator
from tests.conftest import CTX, PARCEL, client_for, make_operator, new_case


def lender():
    with get_sessionmaker().begin() as s:
        op, key = create_operator(s, "Bank", role="lender")
    return {"id": op.id, "key": key}


def _grant(client, cid, lid):
    return client.post(f"/cases/{cid}/access", json={"lender_id": str(lid)})


# ---- case sharing ---------------------------------------------------------------------------

def test_lender_sees_only_granted_cases(client):
    l1, l2 = lender(), lender()
    c1, c2 = str(new_case()), str(new_case())
    lc1 = client_for(l1)
    assert lc1.get(f"/cases/{c1}/lendability").status_code == 404  # nothing granted yet
    assert _grant(client, c1, l1["id"]).status_code == 201
    assert lc1.get(f"/cases/{c1}/lendability").status_code != 404  # 200 or a typed 422 (incomplete case)
    assert lc1.get(f"/cases/{c2}/lendability").status_code == 404  # other case still hidden
    assert client_for(l2).get(f"/cases/{c1}/lendability").status_code == 404  # other lender still hidden


def test_missing_and_ungranted_cases_look_identical():
    l1 = lender()
    cid = str(new_case())
    a = client_for(l1).get(f"/cases/{cid}/lendability")
    b = client_for(l1).get("/cases/00000000-0000-0000-0000-000000000000/lendability")
    assert (a.status_code, a.json()) == (b.status_code, b.json())


def test_revoke_removes_access_and_regrant_restores(client):
    l1 = lender()
    cid = str(new_case())
    lc = client_for(l1)
    _grant(client, cid, l1["id"])
    r = client.delete(f"/cases/{cid}/access/{l1['id']}")
    assert r.status_code == 200 and r.json()["revoked_at"] is not None
    assert lc.get(f"/cases/{cid}/lendability").status_code == 404
    assert _grant(client, cid, l1["id"]).status_code == 201
    assert lc.get(f"/cases/{cid}/lendability").status_code != 404
    rows = client.get(f"/cases/{cid}/access").json()
    assert len(rows) == 1 and rows[0]["revoked_at"] is None


def test_grant_is_idempotent_and_audited(client):
    l1 = lender()
    cid = new_case()
    assert _grant(client, str(cid), l1["id"]).status_code == 201
    assert _grant(client, str(cid), l1["id"]).status_code == 201
    client.delete(f"/cases/{cid}/access/{l1['id']}")
    with get_sessionmaker().begin() as s:
        types = [e.type for e in s.execute(select(Event).where(Event.case_id == cid).order_by(Event.seq)).scalars()]
        assert types == ["created", "access_granted", "access_revoked"]
        assert verify_chain(s, cid) is None


def test_only_the_cases_operator_manages_grants(client):
    l1, b = lender(), make_operator("B")
    cid = str(new_case())
    cb = client_for(b)
    assert _grant(cb, cid, l1["id"]).status_code == 404
    assert cb.get(f"/cases/{cid}/access").status_code == 404
    _grant(client, cid, l1["id"])
    assert cb.delete(f"/cases/{cid}/access/{l1['id']}").status_code == 404
    assert client_for(l1).get(f"/cases/{cid}/lendability").status_code != 404  # B's attempts changed nothing


def test_lender_cannot_manage_grants_and_grant_target_must_be_a_lender(client):
    l1 = lender()
    cid = str(new_case())
    lc = client_for(l1)
    assert _grant(lc, cid, l1["id"]).status_code == 403
    assert lc.get(f"/cases/{cid}/access").status_code == 403
    assert _grant(client, cid, CTX["op_a"]["id"]).status_code == 404  # an operator key is not a lender
    assert _grant(client, cid, "00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.post(f"/cases/{cid}/access", json={"lender_id": str(l1["id"]), "x": 1}).status_code == 422


# ---- retention --------------------------------------------------------------------------------

FAR = datetime.now(timezone.utc) + timedelta(days=3650)


def _closed_case_with_pii(client, to="ABANDONED"):
    cid = new_case()
    p = client.post(f"/cases/{cid}/persons", json={"name": "Sita Devi", "relation": "daughter"}).json()
    client.post(f"/cases/{cid}/documents", json={"type": "7/12", "sha256": "b" * 64, "source": "t",
                                                 "meta": {"note": "Sita Devi, Uruli"}})
    r = client.post(f"/cases/{cid}/transitions", json={"to_state": to, "idempotency_key": "k1",
                                                       "expected_version": 0, "payload": {"reason": "x"}})
    assert r.status_code == 200, r.text
    return cid, p["id"]


def test_retention_erases_closed_case_pii_after_window(client):
    cid, pid = _closed_case_with_pii(client)
    l1 = lender()
    _grant(client, str(cid), l1["id"])
    with get_sessionmaker().begin() as s:
        out = retention.run(s, now=datetime.now(timezone.utc) + timedelta(days=30))  # inside the window
        assert out["cases_erased"] == 0
    with get_sessionmaker().begin() as s:
        out = retention.run(s, now=FAR)
        assert out["cases_erased"] == 1
    with get_sessionmaker().begin() as s:
        p = s.get(Person, UUID(pid))
        assert p.name_enc == retention.ERASED and p.relation is None
        raw = s.execute(text("select name_enc from persons")).scalar_one()
        assert "Sita" not in raw and raw != retention.ERASED  # ciphertext at rest
        assert s.execute(select(Document.meta)).scalar_one() is None
        assert s.get(Case, cid).erased_at is not None
        assert s.execute(select(CaseAccess.revoked_at)).scalar_one() is not None
        types = [e.type for e in s.execute(select(Event).where(Event.case_id == cid).order_by(Event.seq)).scalars()]
        assert types[-1] == "retention_erased"
        assert verify_chain(s, cid) is None  # audit chain still intact
    assert client_for(l1).get(f"/cases/{cid}/lendability").status_code == 404
    with get_sessionmaker().begin() as s:
        assert retention.run(s, now=FAR)["cases_erased"] == 0  # idempotent


def test_retention_keeps_open_cases_and_certified_has_longer_window(client):
    open_case = new_case()  # DRAFT: never erased
    cid, _ = _closed_case_with_pii(client)
    with get_sessionmaker().begin() as s:
        s.execute(text("update cases set state='CERTIFIED' where id=:i"), {"i": cid})
    with get_sessionmaker().begin() as s:
        assert retention.run(s, now=datetime.now(timezone.utc) + timedelta(days=400))["cases_erased"] == 0
    with get_sessionmaker().begin() as s:
        assert retention.run(s, now=FAR)["cases_erased"] == 1
        assert s.get(Case, open_case).erased_at is None


def test_retention_env_override(client, monkeypatch):
    _closed_case_with_pii(client)
    monkeypatch.setenv("RETENTION_CLOSED_DAYS", "1")
    with get_sessionmaker().begin() as s:
        assert retention.run(s, now=datetime.now(timezone.utc) + timedelta(days=2))["cases_erased"] == 1


def test_retention_deletes_old_delivered_outbox_and_revoked_keys():
    new_case()
    old = datetime.now(timezone.utc) - timedelta(days=100)
    with get_sessionmaker().begin() as s:
        op, _ = create_operator(s, "Z")
        s.execute(text("update outbox set delivered_at=:d"), {"d": old})
        s.execute(text("update api_keys set revoked_at=:d where operator_id=:o"), {"d": old, "o": op.id})
    with get_sessionmaker().begin() as s:
        out = retention.run(s)
        assert out["outbox_deleted"] == 1 and out["api_keys_deleted"] == 1
        assert s.execute(select(ApiKey).where(ApiKey.operator_id == CTX["op_a"]["id"])).scalars().first() is not None


def test_retention_drops_expired_confirmation_tokens(client):
    cid = new_case()
    p = client.post(f"/cases/{cid}/persons", json={"name": "Ram", "relation": "son"}).json()
    n = client.post(f"/cases/{cid}/persons/{p['id']}/notices", json={"channel": "in_person"}).json()
    client.post(f"/cases/{cid}/notices/{n['id']}/acknowledge", json={"via": "in_person"})
    c = client.post(f"/cases/{cid}/consents", json={"person_id": p["id"], "decision": "granted",
                                                    "channel": "in_person"})
    assert c.status_code == 201 and c.json()["awaiting_confirmation"]
    with get_sessionmaker().begin() as s:
        assert retention.run(s, now=datetime.now(timezone.utc) + timedelta(days=3))["expired_tokens_dropped"] == 1
        rec = s.execute(select(Consent.record)).scalar_one()
        assert rec["confirmation"] is None
