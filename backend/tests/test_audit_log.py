"""Audit log is append-only: insert works; update, delete and truncate all fail."""
import uuid
from datetime import UTC, datetime

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError

from app.db import get_engine
from app.domain.audit import AuditEntry
from app.infrastructure.audit_log import SqlAuditLog, audit_log_table

FIXED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


class FixedClock:
    def now(self) -> datetime:
        return FIXED


def _entry(actor: str, case_id: uuid.UUID | None = None) -> AuditEntry:
    return AuditEntry(FixedClock().now(), actor, "case.create", "case", "c-1", case_id, "cid-12345678")


def _append(actor: str) -> int:
    with get_engine().begin() as conn:
        SqlAuditLog(conn).append(_entry(actor))
        return conn.execute(sa.select(sa.func.max(audit_log_table.c.id))).scalar_one()


def test_append_and_read_back_with_injected_time() -> None:
    actor = "operator:" + uuid.uuid4().hex
    _append(actor)
    with get_engine().connect() as conn:
        rows = [r for r in SqlAuditLog(conn).read_all() if r.actor == actor]
    assert len(rows) == 1 and rows[0].occurred_at == FIXED and rows[0].correlation_id == "cid-12345678"


def test_update_fails() -> None:
    row_id = _append("operator:upd")
    with pytest.raises(DBAPIError, match="append-only"), get_engine().begin() as conn:
        conn.execute(sa.update(audit_log_table).where(audit_log_table.c.id == row_id).values(action="tampered"))


def test_delete_fails() -> None:
    row_id = _append("operator:del")
    with pytest.raises(DBAPIError, match="append-only"), get_engine().begin() as conn:
        conn.execute(sa.delete(audit_log_table).where(audit_log_table.c.id == row_id))


def test_truncate_fails() -> None:
    _append("operator:trunc")
    with pytest.raises(DBAPIError, match="append-only"), get_engine().begin() as conn:
        conn.execute(sa.text("TRUNCATE audit_log"))


def test_row_is_unchanged_after_failed_tamper() -> None:
    row_id = _append("operator:intact")
    with pytest.raises(DBAPIError), get_engine().begin() as conn:
        conn.execute(sa.update(audit_log_table).where(audit_log_table.c.id == row_id).values(actor="evil"))
    with get_engine().connect() as conn:
        actor = conn.execute(sa.select(audit_log_table.c.actor).where(audit_log_table.c.id == row_id)).scalar_one()
    assert actor == "operator:intact"


def test_app_role_cannot_update_or_delete_even_without_trigger_reasoning() -> None:
    row_id = _append("operator:role")
    for stmt in (sa.update(audit_log_table).where(audit_log_table.c.id == row_id).values(action="x"),
                 sa.delete(audit_log_table).where(audit_log_table.c.id == row_id)):
        with pytest.raises(DBAPIError, match="permission denied"), get_engine().begin() as conn:
            conn.execute(sa.text("SET LOCAL ROLE hissa_app"))
            conn.execute(stmt)
