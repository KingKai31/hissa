import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

os.environ["FIELD_KEY"] = Fernet.generate_key().decode()  # throwaway test key

_override = os.environ.get("HISSA_TEST_DB")  # read before .env loads: the override must come from the shell

from app.config import database_url  # noqa: E402  (loads root .env)
from tests.db_guard import check_test_database  # noqa: E402

_dev_url = make_url(database_url())
check_test_database(_dev_url, _override, os.environ)  # at import: no fixture or test runs if refused
TEST_DB = os.environ.get("HISSA_TEST_DB", "hissa_test")  # a separate name lets concurrent sessions avoid each other
TEST_URL = _dev_url.set(database=TEST_DB)
os.environ["DATABASE_URL"] = TEST_URL.render_as_string(hide_password=False)

from app.db import get_engine, get_sessionmaker  # noqa: E402
from app.models import (  # noqa: E402
    Consent, ConsentStatus, Document, Notice, Packet, Person, PersonRole,
)
from app.security import create_operator, limiter  # noqa: E402
from app.services import create_case  # noqa: E402

CTX: dict = {}

PARCEL = dict(state="MH", district="Pune", taluka="Haveli", village="Uruli", survey_no="12", hissa_no="3A")


@pytest.fixture(scope="session", autouse=True)
def _database():
    admin = _dev_url.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as c:
        if not c.execute("select 1 from pg_database where datname=%s", (TEST_DB,)).fetchone():
            c.execute(f'create database "{TEST_DB}"')
    eng = get_engine()
    with eng.begin() as c:
        c.execute(text("drop schema public cascade; create schema public"))
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean():
    with get_engine().begin() as c:
        c.execute(text(
            "truncate outbox, events, consents, notices, relations, documents, packets, stall_codes, "
            "persons, parcels, cases, api_keys, operators restart identity cascade"
        ))
    limiter.reset()
    CTX["op_a"] = make_operator("A")


@pytest.fixture
def session():
    with get_sessionmaker().begin() as s:
        yield s


def make_operator(name="X"):
    with get_sessionmaker().begin() as s:
        op, key = create_operator(s, name)
        return {"id": op.id, "key": key}


def client_for(op):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app, headers={"X-API-Key": op["key"]})


@pytest.fixture
def client():
    return client_for(CTX["op_a"])


@pytest.fixture
def anon():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def new_case(op=None) -> uuid.UUID:
    with get_sessionmaker().begin() as s:
        return create_case(s, PARCEL, (op or CTX["op_a"])["id"]).id


def seed_ready_for_packet(case_id, consent=ConsentStatus.granted, heirs=2):
    """Add documents, heirs with consents (and a packet) so all guards can pass."""
    with get_sessionmaker().begin() as s:
        s.add(Document(case_id=case_id, type="7/12", sha256="a" * 64, source="upload"))
        for i in range(heirs):
            p = Person(case_id=case_id, role=PersonRole.heir, name_enc=f"Heir {i}", gender="F")
            s.add(p)
            s.flush()
            s.add(Notice(case_id=case_id, person_id=p.id, channel="sakhi", sent_at=datetime.now(timezone.utc)))
            s.add(Consent(case_id=case_id, person_id=p.id, status=consent))
        s.add(Packet(case_id=case_id, kind="e-Hakk"))
