"""Ports (interfaces) that later streams and infrastructure fill.

Responsible for: declaring the seams only. Streams B-F supply implementations.
Must not: contain any implementation or default behaviour.
"""
from typing import Protocol

from app.domain.audit import AuditEntry
from app.domain.routing import RouteKey


class AuditLog(Protocol):
    """Append-only sink for audit entries."""

    def append(self, entry: AuditEntry) -> None:
        """Record one entry; never update or delete."""
        ...


class JurisdictionRouter(Protocol):
    """Stream C: resolve a RouteKey to exactly one rule module id, or refuse."""

    def resolve(self, key: RouteKey) -> str:
        """Return the single rule module id for the key."""
        ...
