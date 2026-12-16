"""SQLAlchemy store for a case's lifecycle state (the cases.lifecycle column).

Responsible for: reading and writing that one column, with the operator scope inside every query and a row
lock when a step will write.
Must not: touch cases.state or any legacy column, or decide anything about the case.
"""
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.service_errors import case_not_found
from app.models import Case, Person


class SqlLifecycleStore:
    """One per request, over the operator's own transaction."""

    def __init__(self, session: Session, operator_id: UUID) -> None:
        self._s = session
        self._operator = operator_id

    def _case(self, case_id: UUID, *, for_update: bool) -> Case:
        q = select(Case).where(Case.id == case_id, Case.operator_id == self._operator)
        if for_update:
            q = q.with_for_update()
        case = self._s.execute(q).scalar_one_or_none()
        if case is None:
            raise case_not_found()
        return case

    def load(self, case_id: UUID, *, for_update: bool) -> dict[str, Any] | None:
        """Stored lifecycle JSON, or None if the case has never been driven."""
        return self._case(case_id, for_update=for_update).lifecycle

    def save(self, case_id: UUID, state: dict[str, Any]) -> None:
        """Replace the lifecycle column only."""
        self._case(case_id, for_update=False).lifecycle = state
        self._s.flush()

    def list_cases(self, limit: int) -> list[tuple[UUID, dict[str, Any] | None]]:
        """This operator's cases, newest first."""
        q = select(Case.id, Case.lifecycle).where(Case.operator_id == self._operator)
        rows = self._s.execute(q.order_by(Case.created_at.desc(), Case.id).limit(limit)).all()
        return [(r[0], r[1]) for r in rows]

    def person_names(self, case_id: UUID) -> dict[str, str]:
        """Name by person id on this operator's case."""
        self._case(case_id, for_update=False)
        rows = self._s.execute(select(Person.id, Person.name_enc).where(Person.case_id == case_id)).all()
        return {str(r[0]): r[1] for r in rows}

    def person_ids(self, case_id: UUID) -> frozenset[str]:
        """Ids of persons on this operator's case."""
        self._case(case_id, for_update=False)
        rows = self._s.execute(select(Person.id).where(Person.case_id == case_id)).scalars()
        return frozenset(str(i) for i in rows)
