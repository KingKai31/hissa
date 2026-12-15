"""Ports (interfaces) that later streams and infrastructure fill.

Responsible for: declaring the seams only. Streams B-F supply implementations.
Must not: contain any implementation or default behaviour.
"""
from typing import Protocol

from app.domain.audit import AuditEntry
from app.domain.routing import Refused, Resolved, RouteRequest


class AuditLog(Protocol):
    """Append-only sink for audit entries."""

    def append(self, entry: AuditEntry) -> None:
        """Record one entry; never update or delete."""
        ...


class JurisdictionRouter(Protocol):
    """Resolve a RouteRequest to exactly one rule module, or refuse."""

    def resolve(self, req: RouteRequest) -> Resolved | Refused:
        """Return the single resolution, or every applicable refusal."""
        ...
