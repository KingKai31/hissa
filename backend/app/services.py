from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .audit import append_event
from .models import (
    Case, Consent, ConsentStatus, Document, Event, Notice, Packet, Parcel, Person, PersonRole,
)
from .protections import PRIMARY_PURPOSE, is_female
from .statemachine import Facts, State, check_transition

RESOLVED = (ConsentStatus.granted, ConsentStatus.undetermined)


class CaseNotFound(Exception):
    pass


class StaleVersion(Exception):
    def __init__(self, current: int):
        self.current = current


class IdempotencyMismatch(Exception):
    pass


@dataclass(frozen=True)
class TransitionResult:
    case_id: UUID
    state: str
    version: int


def create_case(s: Session, parcel: dict, operator_id: Optional[UUID] = None, actor: str = "system") -> Case:
    case = Case(operator_id=operator_id, state=State.DRAFT, version=0)
    s.add(case)
    s.flush()
    s.add(Parcel(case_id=case.id, **parcel))
    append_event(s, case.id, "created", None, State.DRAFT.value, 0, actor, {})
    s.flush()
    s.refresh(case)
    return case


def build_facts(s: Session, case_id: UUID) -> Facts:
    count = lambda q: s.execute(q).scalar_one()
    heirs = (Person.case_id == case_id) & (Person.role == PersonRole.heir) & Person.listed.is_(True)
    return Facts(
        has_parcel=count(select(func.count()).select_from(Parcel).where(Parcel.case_id == case_id)) > 0,
        document_count=count(select(func.count()).select_from(Document).where(Document.case_id == case_id)),
        heir_count=count(select(func.count()).select_from(Person).where(heirs)),
        consent_total=count(select(func.count()).select_from(Consent).where(Consent.case_id == case_id)),
        heirs_resolved=count(
            select(func.count()).select_from(Person).join(Consent, Consent.person_id == Person.id)
            .where(heirs, Consent.status.in_(RESOLVED), Consent.purpose == PRIMARY_PURPOSE)
        ),
        heirs_noticed=count(
            select(func.count(func.distinct(Person.id))).select_from(Person)
            .join(Notice, Notice.person_id == Person.id).where(heirs)
        ),
        has_packet=count(select(func.count()).select_from(Packet).where(Packet.case_id == case_id)) > 0,
    )


def women_listed(s: Session, case_id: UUID) -> int:
    rows = s.execute(
        select(Person.gender, Person.relation).where(
            Person.case_id == case_id, Person.role == PersonRole.heir, Person.listed.is_(True))
    ).all()
    return sum(1 for g, r in rows if is_female(g, r))


def transition(
    s: Session, case_id: UUID, to_state: State, idempotency_key: str,
    expected_version: int, actor: str = "operator", payload: Optional[dict] = None,
) -> TransitionResult:
    """Apply one transition. Caller owns the transaction (commit on success).
    Raises CaseNotFound, StaleVersion, IdempotencyMismatch, TransitionError."""
    payload = payload or {}
    case = s.execute(select(Case).where(Case.id == case_id).with_for_update()).scalar_one_or_none()
    if case is None:
        raise CaseNotFound()
    prior = s.execute(
        select(Event).where(Event.case_id == case_id, Event.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if prior is not None:
        if prior.to_state != to_state.value or prior.payload.get("request") != payload:
            raise IdempotencyMismatch()
        return TransitionResult(case_id, prior.to_state, prior.version)
    if case.version != expected_version:
        raise StaleVersion(case.version)
    check_transition(case.state, to_state, build_facts(s, case_id), payload)
    from_state = case.state
    if to_state == State.REACH:
        case.women_baseline = women_listed(s, case_id)
    elif to_state == State.PACKET_READY:
        case.women_at_packet = women_listed(s, case_id)
    elif to_state == State.CERTIFIED:
        case.women_at_certification = women_listed(s, case_id)
    case.state, case.version = to_state, case.version + 1
    append_event(
        s, case_id, "transition", from_state.value, to_state.value, case.version, actor,
        {"request": payload}, idempotency_key,
    )
    return TransitionResult(case_id, to_state.value, case.version)
