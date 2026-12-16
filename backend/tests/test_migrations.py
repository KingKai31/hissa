"""Every migration applies and rolls back against a seeded database."""
import os
import uuid
from pathlib import Path

import psycopg
import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.engine import make_url

from alembic import command

MIGRATION_DB = "hissa_migration_test"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def cfg():
    base = make_url(os.environ["DATABASE_URL"])
    admin = base.set(drivername="postgresql", database=base.database).render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"drop database if exists {MIGRATION_DB} with (force)")
        c.execute(f"create database {MIGRATION_DB}")
    url = base.set(database=MIGRATION_DB).render_as_string(hide_password=False)
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    config.attributes["url"] = url
    yield config
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"drop database if exists {MIGRATION_DB} with (force)")


def _engine(cfg: Config) -> sa.Engine:
    return sa.create_engine(cfg.attributes["url"])


def _seed(eng: sa.Engine) -> uuid.UUID:
    op_id, case_id = uuid.uuid4(), uuid.uuid4()
    with eng.begin() as c:
        c.execute(sa.text("insert into operators(id,name_enc,active) values (:i,'n',true)"), {"i": op_id})
        c.execute(sa.text("insert into cases(id,state,version,operator_id) values (:c,'DRAFT',0,:o)"),
                  {"c": case_id, "o": op_id})
        c.execute(sa.text("insert into parcels(id,case_id,state,district,taluka,village,survey_no,hissa_no) "
                          "values (:i,:c,'MH','Pune','Haveli','Uruli','12','3A')"), {"i": uuid.uuid4(), "c": case_id})
        c.execute(sa.text("insert into persons(id,case_id,role,name_enc,alive,is_minor) "
                          "values (:i,:c,'heir','x',true,false)"), {"i": uuid.uuid4(), "c": case_id})
        c.execute(sa.text("insert into documents(id,case_id,type,sha256,source) "
                          "values (:i,:c,'7/12',:h,'upload')"), {"i": uuid.uuid4(), "c": case_id, "h": "a" * 64})
    return case_id


def _tables(eng: sa.Engine) -> set[str]:
    return set(sa.inspect(eng).get_table_names()) - {"alembic_version"}


def test_every_migration_upgrades_and_downgrades_with_seed_data_intact(cfg: Config) -> None:
    revisions = [s.revision for s in reversed(list(ScriptDirectory.from_config(cfg).walk_revisions()))]
    assert revisions[0] == "0001" and revisions[-1] == "0006"
    command.upgrade(cfg, "0001")
    eng = _engine(cfg)
    case_id = _seed(eng)

    for rev in revisions[1:]:
        command.upgrade(cfg, rev)

    with eng.connect() as c:
        versions = c.execute(sa.text("select count(*) from parcel_versions where case_id=:c"), {"c": case_id})
        assert versions.scalar_one() == 1
        assert c.execute(sa.text("select survey_no from survey_labels")).scalar_one() == "12"

    for previous in reversed(revisions[:-1]):
        command.downgrade(cfg, previous)
        with eng.connect() as c:
            assert c.execute(sa.text("select count(*) from cases where id=:c"), {"c": case_id}).scalar_one() == 1

    assert "juridical_events" not in _tables(eng) and "audit_log" not in _tables(eng)
    command.downgrade(cfg, "base")
    assert _tables(eng) == set()

    command.upgrade(cfg, "head")
    assert {"juridical_events", "audit_log", "parcel_versions"} <= _tables(eng)
    eng.dispose()
