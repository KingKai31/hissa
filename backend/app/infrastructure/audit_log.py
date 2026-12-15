"""Append-only audit log: write path and read-back.

Responsible for: inserting audit rows into the audit_log table (its own table,
never shared with mutable domain data) through parameterised Core statements.
Must not: update or delete rows (the database also refuses), or store secrets.
"""
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from app.domain.audit import AuditEntry

audit_log_table = sa.Table(
    "audit_log",
    sa.MetaData(),
    sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
    sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("actor", sa.String(100), nullable=False),
    sa.Column("action", sa.String(100), nullable=False),
    sa.Column("object_type", sa.String(50), nullable=False),
    sa.Column("object_id", sa.String(100)),
    sa.Column("case_id", sa.Uuid),
    sa.Column("correlation_id", sa.String(64), nullable=False),
)


class SqlAuditLog:
    """AuditLog port backed by Postgres, bound to one connection/transaction."""

    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def append(self, entry: AuditEntry) -> None:
        """Insert one audit row."""
        self._conn.execute(
            sa.insert(audit_log_table).values(
                occurred_at=entry.occurred_at, actor=entry.actor, action=entry.action,
                object_type=entry.object_type, object_id=entry.object_id,
                case_id=entry.case_id, correlation_id=entry.correlation_id,
            )
        )

    def read_all(self) -> Sequence[Any]:
        """Return all rows oldest first (test and admin use)."""
        return self._conn.execute(sa.select(audit_log_table).order_by(audit_log_table.c.id)).all()

