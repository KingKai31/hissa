"""Audit entry value type.

Responsible for: the shape of one audit record (who, what, which object, when).
Must not: be mutable, or carry secrets or free-form personal data.
"""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class AuditEntry:
    """One immutable audit record."""

    occurred_at: datetime
    actor: str
    action: str
    object_type: str
    object_id: str | None
    case_id: UUID | None
    correlation_id: str
