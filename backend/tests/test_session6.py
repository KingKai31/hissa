import json
import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import casework
from app.audit import verify_chain
from app.db import get_engine, get_sessionmaker
from app.models import Base, Event, Packet
from app.protections import is_spoken_pin, needs_protection, is_female
from tests.conftest import CTX, PARCEL, client_for, make_operator, new_case

SAKHI = {"channel": "sakhi"}


def person(c, cid, name, relation, role="heir"):
    r = c.post(f"/cases/{cid}/persons", json={"name": name, "relation": relation, "role": role})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def notice(c, cid, pid, channel="sakhi", ack=True, **kw):
    r = c.post(f"/cases/{cid}/persons/{pid}/notices", json={"channel": channel, **kw})
    if r.status_code != 201 or not ack:
        return r
    a = c.post(f"/cases/{cid}/notices/{r.json()['id']}/acknowledge", json={"via": channel})
    assert a.status_code == 200, a.text
    return r


def consent(c, cid, pid, decision="granted", channel="sakhi", **kw):
    return c.post(f"/cases/{cid}/consents",
                  json={"person_id": pid, "decision": decision, "channel": channel, **kw})


def grant(c, cid, pid, **kw):
    r = consent(c, cid, pid, **kw)
    assert r.status_code == 201, r.text
    cf = c.post(f"/cases/{cid}/consents/{r.json()['id']}/confirm", json={"token": r.json()["confirmation_token"]})
    assert cf.status_code == 200, cf.text
    return cf.json()


def codes(r):
    d = r.json()["detail"]
    return d["code"] if isinstance(d, dict) else d


# ---- auth ---------------------------------------------------------------------------

def test_auth_required_and_keys_hashed(anon):
    cid = new_case()
    assert anon.get(f"/cases/{cid}").status_code == 401
    assert client_for({"key": "hk_nope"}).get(f"/cases/{cid}").status_code == 401
    key = CTX["op_a"]["key"]
    with get_sessionmaker().begin() as s:
        hashes = [r[0] for r in s.execute(text("select key_hash from api_keys"))]
    assert hashes and key not in hashes and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes)
    with get_sessionmaker().begin() as s:
        s.execute(text("update api_keys set revoked_at = now()"))
    assert client_for(CTX["op_a"]).get(f"/cases/{cid}").status_code == 401


# ---- persons / relations / documents -------------------------------------------------

def test_initiator_submits_only_name_and_relation(client):
    cid = new_case()
    for extra in ({"gender": "F"}, {"is_minor": True}, {"alive": False}, {"phone": "1"}):
        r = client.post(f"/cases/{cid}/persons", json={"name": "Sita", "relation": "daughter", **extra})
        assert r.status_code == 422
    pid = person(client, cid, "Sita", "Daughter")
    p = client.get(f"/cases/{cid}/persons").json()[0]
    assert p["relation"] == "daughter" and p["gender"] is None and p["listed"] is True
    # heir's own flow fills the rest, but only after acknowledging the notice
    r = client.put(f"/cases/{cid}/persons/{pid}/profile", json={"gender": "F"})
    assert r.status_code == 422 and codes(r) == "notice_not_acknowledged"
    notice(client, cid, pid)
    r = client.put(f"/cases/{cid}/persons/{pid}/profile", json={"gender": "F", "is_minor": False})
    assert r.status_code == 200 and r.json()["gender"] == "F"
    assert client.patch(f"/cases/{cid}/persons/{pid}", json={"name": "Sita D"}).json()["name"] == "Sita D"
    assert client.patch(f"/cases/{cid}/persons/{pid}", json={"gender": "M"}).status_code == 422
    assert client.patch(f"/cases/{cid}/persons/{pid}", json={}).status_code == 422


def test_relations_documents(client):
    cid, other = new_case(), new_case()
    a, b = person(client, cid, "A", "wife"), person(client, cid, "B", "son")
    x = person(client, other, "X", "son")
    body = {"from_person_id": a, "to_person_id": b, "kind": "parent_of"}
    assert client.post(f"/cases/{cid}/relations", json=body).status_code == 201
    assert client.post(f"/cases/{cid}/relations", json=body).status_code == 409
    assert client.post(f"/cases/{cid}/relations", json={**body, "to_person_id": a}).status_code == 422
    assert client.post(f"/cases/{cid}/relations", json={**body, "to_person_id": x}).status_code == 404
    d = {"type": "7/12", "sha256": "a" * 64, "source": "upload"}
    assert client.post(f"/cases/{cid}/documents", json=d).status_code == 201
    assert client.post(f"/cases/{cid}/documents", json={**d, "sha256": "zz"}).status_code == 422
    assert client.post(f"/cases/{cid}/documents", json={**d, "content": "blob"}).status_code == 422
    assert client.post(f"/cases/{cid}/documents", json={**d, "meta": {"aadhaar_no": "1"}}).status_code == 422


# ---- notices -------------------------------------------------------------------------

def test_notice_channel_rules_for_women():
    c = client_for(CTX["op_a"])
    cid = new_case()
    dau, son, cousin = person(c, cid, "D", "daughter"), person(c, cid, "S", "son"), person(c, cid, "C", "cousin")
    for ch in ("whatsapp", "sms", "ivr"):
        r = notice(c, cid, dau, ch, ack=False)
        assert r.status_code == 422 and codes(r) == "protected_channel"
    assert notice(c, cid, dau, "sakhi", ack=False, via_initiator=True).status_code == 422
    assert notice(c, cid, dau, "in_person", ack=False, via_initiator=True).status_code == 422
    assert notice(c, cid, cousin, "whatsapp", ack=False).status_code == 422  # unknown gender: fail safe
    assert notice(c, cid, dau, "sakhi", ack=False).status_code == 201
    assert notice(c, cid, dau, "in_person", ack=False).status_code == 201
    assert notice(c, cid, son, "whatsapp", ack=False).status_code == 201
    n = notice(c, cid, dau, "sakhi", ack=False).json()
    bad = c.post(f"/cases/{cid}/notices/{n['id']}/acknowledge", json={"via": "whatsapp"})
    assert bad.status_code == 422
    ok = c.post(f"/cases/{cid}/notices/{n['id']}/acknowledge", json={"via": "in_person"})
    assert ok.json()["acknowledged_at"] is not None


def test_gender_declared_f_is_protected_even_if_relation_is_male_word():
    assert needs_protection("F", "son") and not needs_protection("M", "daughter")
    assert needs_protection(None, "daughter") and not needs_protection(None, "son")
    assert is_female(None, "wife") and not is_female(None, "cousin")


# ---- consent ---------------------------------------------------------------------------

def test_consent_token_flow_and_pin_rejection(client):
    cid = new_case()
    pid = person(client, cid, "D", "daughter")
    r = consent(client, cid, pid)
    assert r.status_code == 422 and codes(r) == "notice_not_acknowledged"
    notice(client, cid, pid)
    r = consent(client, cid, pid, channel="whatsapp")
    assert codes(r) == "protected_channel"
    r = consent(client, cid, pid, via_initiator=True)
    assert codes(r) == "protected_channel"
    r = consent(client, cid, pid)
    j = r.json()
    assert r.status_code == 201 and j["status"] == "pending" and j["choice"] == "keep_share"
    assert j["awaiting_confirmation"] and len(j["confirmation_token"]) >= 30
    url = f"/cases/{cid}/consents/{j['id']}/confirm"
    for pin in ("1234", "123456", "short"):
        assert codes(client.post(url, json={"token": pin})) == "pin_not_accepted"
    bad = client.post(url, json={"token": "x" * 32})
    assert bad.status_code == 403
    assert client.get(f"/cases/{cid}/consents").json()[0]["status"] == "pending"
    ok = client.post(url, json={"token": j["confirmation_token"]})
    assert ok.json()["status"] == "granted" and not ok.json()["awaiting_confirmation"]
    assert ok.json()["confirmation_token"] is None
    assert codes(client.post(url, json={"token": j["confirmation_token"]})) == "not_awaiting_confirmation"
    with get_sessionmaker().begin() as s:  # only the hash is stored
        rec = s.execute(text("select record from consents")).scalar_one()
    assert j["confirmation_token"] not in json.dumps(rec)
    # revoke, then per-purpose rows are independent
    rv = client.post(f"/cases/{cid}/consents/{j['id']}/revoke")
    assert rv.json()["status"] == "revoked" and rv.json()["revoked_at"]
    other = consent(client, cid, pid, purpose="voice_contact").json()
    assert other["id"] != j["id"] and len(client.get(f"/cases/{cid}/consents").json()) == 2
    assert consent(client, cid, pid, purpose="nope").status_code == 422


def test_token_expiry(client, monkeypatch):
    cid = new_case()
    pid = person(client, cid, "S", "son")
    notice(client, cid, pid, "whatsapp")
    j = consent(client, cid, pid, channel="whatsapp").json()
    later = datetime.now(timezone.utc) + timedelta(hours=25)
    monkeypatch.setattr(casework, "_now", lambda: later)
    r = client.post(f"/cases/{cid}/consents/{j['id']}/confirm", json={"token": j["confirmation_token"]})
    assert codes(r) == "token_expired"


def test_safe_word_refusal_resets_to_keep_share_and_is_not_audited(client):
    cid = new_case()
    pid = person(client, cid, "D", "daughter")
    notice(client, cid, pid)
    r = consent(client, cid, pid, choice="release", safe_word=True, channel="whatsapp")  # any channel may refuse
    j = r.json()
    assert r.status_code == 201 and j["status"] == "declined" and j["choice"] == "keep_share"
    assert j["confirmation_token"] is None and not j["awaiting_confirmation"]
    c = client.get(f"/cases/{cid}").json()
    assert c["fee_eligible"] is True and c["dlsa_flag"] is False and c["cool_off_until"] is None
    ev = client.get(f"/cases/{cid}/events").json()
    assert "safe" not in json.dumps(ev).lower()
    # safe word also overrides an earlier granted release
    g = grant(client, cid, pid)
    assert g["status"] == "granted"
    r = consent(client, cid, pid, safe_word=True)
    assert r.json()["status"] == "declined"


def test_release_sale_cooloff_dlsa_and_fee(client, monkeypatch):
    cid = new_case()
    pid = person(client, cid, "D", "daughter")
    notice(client, cid, pid)
    r = consent(client, cid, pid, choice="release")
    j = r.json()
    cool = datetime.fromisoformat(j["cool_off_until"])
    assert abs((cool - datetime.now(timezone.utc)) - timedelta(days=30)) < timedelta(minutes=5)
    c = client.get(f"/cases/{cid}").json()
    assert c["dlsa_flag"] is True and c["cool_off_until"] and c["fee_eligible"] is True  # not granted yet
    url = f"/cases/{cid}/consents/{j['id']}/confirm"
    r = client.post(url, json={"token": j["confirmation_token"]})
    assert r.status_code == 422 and codes(r) == "cool_off_active"
    # re-posting does not reset the clock
    j2 = consent(client, cid, pid, choice="sale").json()
    assert j2["cool_off_until"] == j["cool_off_until"]
    monkeypatch.setattr(casework, "_now", lambda: datetime.now(timezone.utc) + timedelta(days=30, hours=12))
    r = client.post(f"/cases/{cid}/consents/{j2['id']}/confirm", json={"token": j2["confirmation_token"]})
    assert r.status_code == 200 and r.json()["status"] == "granted" and r.json()["choice"] == "sale"
    c = client.get(f"/cases/{cid}").json()
    assert c["fee_eligible"] is False and c["dlsa_flag"] is True
    client.post(f"/cases/{cid}/consents/{j2['id']}/revoke")
    c = client.get(f"/cases/{cid}").json()
    assert c["fee_eligible"] is True and c["dlsa_flag"] is True  # DLSA flag is sticky


def test_men_release_has_no_cooloff(client):
    cid = new_case()
    pid = person(client, cid, "S", "son")
    notice(client, cid, pid, "whatsapp")
    j = consent(client, cid, pid, channel="whatsapp", choice="release").json()
    assert j["cool_off_until"] is None and client.get(f"/cases/{cid}").json()["dlsa_flag"] is False


def test_minor_needs_guardian_and_conflict_is_flagged(client):
    cid = new_case()
    kid, mum, uncle = person(client, cid, "K", "son"), person(client, cid, "M", "wife"), person(client, cid, "U", "uncle", "other")
    notice(client, cid, kid, "whatsapp")
    notice(client, cid, mum)
    assert client.put(f"/cases/{cid}/persons/{kid}/profile", json={"is_minor": True}).status_code == 200
    assert codes(consent(client, cid, kid, channel="whatsapp")) == "guardian_required"
    j = consent(client, cid, kid, channel="whatsapp", guardian_person_id=uncle).json()
    assert j["guardian_conflict"] is False and j["guardian_person_id"] == uncle
    assert client.get(f"/cases/{cid}").json()["dlsa_flag"] is False
    j = consent(client, cid, kid, channel="whatsapp", guardian_person_id=mum).json()  # mother is an heir
    assert j["guardian_conflict"] is True
    assert client.get(f"/cases/{cid}").json()["dlsa_flag"] is True
    assert codes(consent(client, cid, kid, channel="whatsapp", guardian_person_id=kid)) == "invalid_guardian"


# ---- guards through the API ---------------------------------------------------------------

def to_state(c, cid, to, v, payload=None):
    return c.post(f"/cases/{cid}/transitions", json={
        "to_state": to, "idempotency_key": f"{to}-{v}", "expected_version": v, "payload": payload or {}})


def test_guards_and_women_retention(client):
    cid = new_case()
    client.post(f"/cases/{cid}/documents", json={"type": "7/12", "sha256": "b" * 64, "source": "u"})
    d1, d2, son = person(client, cid, "D1", "daughter"), person(client, cid, "D2", "daughter"), person(client, cid, "S", "son")
    for v, st in enumerate(["INTAKE", "HEIR_GRAPH", "REACH"]):
        assert to_state(client, cid, st, v).status_code == 200
    # REACH -> SAMVAD: notice for every heir
    notice(client, cid, d1)
    notice(client, cid, son, "whatsapp", ack=False)
    r = to_state(client, cid, "SAMVAD", 3)
    assert r.status_code == 422 and "notice" in r.json()["detail"]["message"]
    notice(client, cid, d2)
    assert to_state(client, cid, "SAMVAD", 3).status_code == 200
    # SAMVAD -> PACKET_READY: every heir granted or undetermined/DLSA
    grant(client, cid, d1)
    consent(client, cid, d2)  # pending is not enough
    assert to_state(client, cid, "PACKET_READY", 4).status_code == 422
    grant(client, cid, d2)
    assert to_state(client, cid, "PACKET_READY", 4).status_code == 422  # son has no consent
    assert consent(client, cid, son, "undetermined", channel="whatsapp").status_code == 201
    # a woman is dropped from the list before the packet is built
    assert client.patch(f"/cases/{cid}/persons/{d2}", json={"listed": False}).json()["listed"] is False
    assert to_state(client, cid, "PACKET_READY", 4).status_code == 200
    with get_sessionmaker().begin() as s:
        s.add(Packet(case_id=cid, kind="e-Hakk"))
    assert to_state(client, cid, "HANDED_OVER", 5).status_code == 200
    assert to_state(client, cid, "NOTICE_PERIOD", 6).status_code == 200
    for bad in ({}, {"certificate_ref": "  "}, {"certificate_ref": 5}):
        assert to_state(client, cid, "CERTIFIED", 7, bad).status_code == 422
    assert to_state(client, cid, "CERTIFIED", 7, {"certificate_ref": "C-1"}).status_code == 200
    m = client.get("/metrics/women-retention").json()
    assert m["at_packet"] == {"cases": 1, "women_at_baseline": 2, "women_retained": 1, "share": 0.5}
    assert m["at_certification"]["share"] == 0.5
    # other operators do not see this case's numbers
    assert client_for(make_operator("B")).get("/metrics/women-retention").json()["at_packet"]["share"] is None
    with get_sessionmaker().begin() as s:
        assert verify_chain(s, cid) is None


# ---- audit coverage ----------------------------------------------------------------------

def test_every_write_is_audited_without_pii(client):
    cid = new_case()
    n0 = lambda: len(client.get(f"/cases/{cid}/events").json())
    seen = [n0()]

    def step(r):
        assert r.status_code in (200, 201), r.text
        seen.append(n0())
        assert seen[-1] > seen[-2], "write was not audited"
        return r.json()

    a = step(client.post(f"/cases/{cid}/persons", json={"name": "Ramabai Kulkarni", "relation": "wife"}))["id"]
    b = step(client.post(f"/cases/{cid}/persons", json={"name": "Sunil Kulkarni", "relation": "son"}))["id"]
    step(client.patch(f"/cases/{cid}/persons/{b}", json={"relation": "son"}))
    step(client.post(f"/cases/{cid}/relations", json={"from_person_id": a, "to_person_id": b, "kind": "parent_of"}))
    step(client.post(f"/cases/{cid}/documents", json={"type": "7/12", "sha256": "c" * 64, "source": "u"}))
    nid = step(client.post(f"/cases/{cid}/persons/{a}/notices", json={"channel": "sakhi"}))["id"]
    step(client.post(f"/cases/{cid}/notices/{nid}/acknowledge", json={"via": "sakhi"}))
    step(client.put(f"/cases/{cid}/persons/{a}/profile", json={"gender": "F"}))
    j = step(consent(client, cid, a))
    step(client.post(f"/cases/{cid}/consents/{j['id']}/confirm", json={"token": j["confirmation_token"]}))
    step(client.post(f"/cases/{cid}/consents/{j['id']}/revoke"))
    ev = client.get(f"/cases/{cid}/events").json()
    blob = json.dumps(ev)
    assert "Ramabai" not in blob and "Sunil" not in blob and j["confirmation_token"] not in blob
    assert [e["seq"] for e in ev] == list(range(1, len(ev) + 1))
    with get_sessionmaker().begin() as s:
        assert verify_chain(s, cid) is None


# ---- row-level security ---------------------------------------------------------------------

def test_rls_isolates_operators_via_api():
    a, b = client_for(CTX["op_a"]), client_for(make_operator("B"))
    cid = new_case()
    pid = person(a, cid, "S", "son")
    assert b.get(f"/cases/{cid}").status_code == 404
    assert b.get(f"/cases/{cid}/consents").status_code == 404
    assert b.get(f"/cases/{cid}/events").status_code == 404
    assert b.post(f"/cases/{cid}/persons", json={"name": "X", "relation": "son"}).status_code == 404
    assert b.patch(f"/cases/{cid}/persons/{pid}", json={"name": "Y"}).status_code == 404
    assert to_state(b, cid, "INTAKE", 0).status_code == 404
    assert a.get(f"/cases/{cid}").status_code == 200


def test_rls_enforced_in_database():
    other = make_operator("B")
    cid = new_case()
    person(client_for(CTX["op_a"]), cid, "S", "son")
    tables = ["cases", "persons", "events", "outbox", "parcels", "operators"]

    def counts(op_id):
        with get_engine().begin() as c:
            c.execute(text("SET LOCAL ROLE hissa_app"))
            if op_id:
                c.execute(text("select set_config('app.operator_id', :o, true)"), {"o": str(op_id)})
            return {t: c.execute(text(f"select count(*) from {t}")).scalar() for t in tables}

    mine, theirs, none = counts(CTX["op_a"]["id"]), counts(other["id"]), counts(None)
    assert mine["cases"] == 1 and mine["persons"] == 1 and mine["events"] >= 2 and mine["operators"] == 1
    assert theirs["cases"] == 0 and theirs["persons"] == 0 and theirs["events"] == 0
    assert theirs["outbox"] == 0 and theirs["parcels"] == 0 and theirs["operators"] == 1
    assert all(v == 0 for k, v in none.items())
    with pytest.raises(DBAPIError):  # cannot write another operator's row
        with get_engine().begin() as c:
            c.execute(text("SET LOCAL ROLE hissa_app"))
            c.execute(text("select set_config('app.operator_id', :o, true)"), {"o": str(other["id"])})
            c.execute(text("insert into cases (id, state, version, operator_id) "
                           "values (gen_random_uuid(), 'DRAFT', 0, :o)"), {"o": str(CTX["op_a"]["id"])})
    for sql in ("select * from api_keys", "delete from cases", "delete from persons"):
        with pytest.raises(DBAPIError):
            with get_engine().begin() as c:
                c.execute(text("SET LOCAL ROLE hissa_app"))
                c.execute(text(sql))
    with get_engine().begin() as c:
        assert c.execute(text("select rolbypassrls, rolsuper from pg_roles where rolname='hissa_app'")).one() == (False, False)


# ---- rate limit / exposure / Aadhaar ---------------------------------------------------------------

def test_rate_limit_per_operator(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "3")
    a, b = client_for(CTX["op_a"]), client_for(make_operator("B"))
    cid = new_case()
    assert [a.get(f"/cases/{cid}").status_code for _ in range(3)] == [200] * 3
    r = a.get(f"/cases/{cid}")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert b.get(f"/cases/{uuid.uuid4()}").status_code == 404  # B has its own budget


def _schema_names(client):
    spec = client.get("/openapi.json").json()
    names = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "properties":
                    names.update(v.keys())
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(spec.get("components", {}))
    return spec, names


def test_no_bulk_export_and_no_value_fields(client):
    spec, names = _schema_names(client)
    for path, ops in spec["paths"].items():
        assert not re.search(r"export|bulk|dump|download|backup", path), path
        for method in ops:
            if method == "get":
                # Session 12 adds /health and the WhatsApp verify-token challenge (no case data)
                assert ("{case_id}" in path or path.startswith(("/metrics/", "/voice/")) or path == "/health"), \
                    f"unscoped GET {path}"
    assert client.get("/cases").status_code == 405
    # Session 12: the lender-facing lendability card (owner-requested) is the one sanctioned place a value
    # (P10 + grade) appears; every other schema stays value-free. Open issue: it needs its own lender auth.
    lender_card = {"ValueIn", "ValueOut", "value"}  # "value" = LendabilityCard.value
    assert not [n for n in names if n not in lender_card
                and re.search(r"value|price|valuation|worth|amount|band|rupee", n, re.I)]
    # metrics are aggregates only
    assert set(client.get("/metrics/women-retention").json()) == {"at_packet", "at_certification"}


def test_no_aadhaar_or_otp_anywhere(client):
    bad = re.compile(r"(^|_)(aadhaar|aadhar|uidai|uid|otp|pin)(_|$)", re.I)
    cols = [f"{t.name}.{c.name}" for t in Base.metadata.tables.values() for c in t.columns]
    with get_engine().begin() as c:
        cols += [f"{r[0]}.{r[1]}" for r in c.execute(text(
            "select table_name, column_name from information_schema.columns where table_schema='public'"))]
    _, names = _schema_names(client)
    hits = [n for n in cols + sorted(names) if bad.search(n.split(".")[-1])]
    assert not hits, hits


def test_pin_detection():
    assert is_spoken_pin("1234") and is_spoken_pin("123456789012") and is_spoken_pin("abc")
    assert not is_spoken_pin("A" * 32)
