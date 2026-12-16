"""Ports (interfaces) that later streams and infrastructure fill.

Responsible for: declaring the seams only. Streams B-F supply implementations.
Must not: contain any implementation or default behaviour.
"""
from typing import Any, Protocol
from uuid import UUID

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


class LifecycleStore(Protocol):
    """Persistence of one case's lifecycle state, scoped to the calling operator inside the query."""

    def load(self, case_id: UUID, *, for_update: bool) -> dict[str, Any] | None:
        """Return the stored state, or None if never driven; raise ServiceError(NOT_FOUND) for another tenant's case."""
        ...

    def save(self, case_id: UUID, state: dict[str, Any]) -> None:
        """Replace the stored state."""
        ...

    def list_cases(self, limit: int) -> list[tuple[UUID, dict[str, Any] | None]]:
        """The caller's own cases, newest first, with their stored lifecycle state (None if never driven)."""
        ...

    def person_names(self, case_id: UUID) -> dict[str, str]:
        """Name by person id on the caller's own case."""
        ...

    def person_ids(self, case_id: UUID) -> frozenset[str]:
        """Ids of the persons recorded on this case."""
        ...
