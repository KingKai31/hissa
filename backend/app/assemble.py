"""Build the sibling packages' typed inputs from case rows. Pure reads; nothing is guessed:
missing facts surface as typed issues / 422s, never as defaults that change a legal outcome."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import paths  # noqa: F401
from .models import Case, Consent, ConsentStatus, Document, Person, PersonRole, Relation, RelationKind
from .protections import FEMALE_RELATIONS, MALE_RELATIONS, PRIMARY_PURPOSE
from .statemachine import State

from hissa_case.models import CaseInput, DeceasedDecl, FamilyDeclaration, LandRecord, Member  # noqa: E402
from hissa_rules.models import Gender  # noqa: E402

RECORD_DOCS = ("7/12", "rtc", "8-a", "ferfar")
SPOUSE_WORDS = {"widow", "wife", "husband", "widower", "spouse"}


class Incomplete(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def norm_relation(r: Optional[str]) -> str:
    r = (r or "").strip().lower()
    return "spouse" if r in SPOUSE_WORDS else r


def gender_of(p: Person) -> Optional[Gender]:
    if p.gender and p.gender.upper() in ("M", "F"):
        return Gender(p.gender.upper())
    rel = (p.relation or "").strip().lower()
    if rel in FEMALE_RELATIONS:
        return Gender.F
    if rel in MALE_RELATIONS:
        return Gender.M
    return None


def land_record(docs: list[Document], state: str) -> LandRecord:
    for d in reversed(docs):
        if d.type.lower() in RECORD_DOCS and d.meta and isinstance(d.meta.get("record"), dict):
            try:
                return LandRecord.model_validate({**d.meta["record"], "state": state})
            except ValidationError:  # a malformed upload must be a typed 422, never a 500
                raise Incomplete("bad_land_record", f"document '{d.type}' has a malformed record")
    return LandRecord(state=state)


def documents(s: Session, case_id) -> list[Document]:
    return list(s.execute(select(Document).where(Document.case_id == case_id)
                          .order_by(Document.created_at)).scalars())


def build_case_input(s: Session, case: Case) -> tuple[CaseInput, dict[str, Person]]:
    """Returns (CaseInput, member_id -> Person) for heirs."""
    if case.parcel is None:
        raise Incomplete("no_parcel", "case has no parcel")
    persons = list(s.execute(select(Person).where(Person.case_id == case.id)
                             .order_by(Person.id)).scalars())
    dec = [p for p in persons if p.role == PersonRole.deceased]
    if len(dec) != 1:
        raise Incomplete("deceased_missing", "exactly one deceased person is required")
    d = dec[0]
    dg = gender_of(d)
    if dg is None or d.death_date is None:
        raise Incomplete("deceased_profile_incomplete", "deceased needs gender and death_date")
    rels = list(s.execute(select(Relation).where(Relation.case_id == case.id)).scalars())
    parent_of = {r.to_person_id: r.from_person_id for r in rels if r.kind == RelationKind.parent_of}
    spouse_of: dict = {}
    for r in rels:
        if r.kind == RelationKind.spouse_of:
            spouse_of[r.from_person_id] = r.to_person_id
    mid = lambda pid: "D" if pid == d.id else str(pid)  # noqa: E731
    members, by_id = [], {}
    for p in persons:
        if p.role != PersonRole.heir:
            continue
        g = gender_of(p)
        if g is None:
            raise Incomplete("heir_gender_unknown", f"cannot tell the gender of family relation '{p.relation}'")
        rel = norm_relation(p.relation)
        par = parent_of.get(p.id)
        sp = spouse_of.get(p.id)
        members.append(Member(
            id=str(p.id), name=p.name_enc, relation=rel, gender=g, alive=p.alive,
            death_date=p.death_date, is_minor=p.is_minor,
            parent=mid(par) if par and par != d.id else None,
            spouse_of=mid(sp) if sp and sp != d.id else None,
            migrated=p.migrated, residence=p.residence))
        by_id[str(p.id)] = p
    rec = land_record(documents(s, case.id), case.parcel.state)
    ci = CaseInput(
        id=str(case.id), record=rec,
        family=FamilyDeclaration(
            deceased=DeceasedDecl(name=d.name_enc, gender=dg, death_date=d.death_date),
            members=members))
    return ci, by_id


def mutation_of(state: State) -> str:
    if state == State.CERTIFIED:
        return "RECORDED"
    if state in (State.HANDED_OVER, State.NOTICE_PERIOD):
        return "PENDING"
    return "NOT_STARTED"


def heirs_documented(s: Session, case: Case, heirs: dict[str, Person]) -> bool:
    live = [p for p in heirs.values() if p.alive and p.listed]
    if not live:
        return False
    granted = {c.person_id for c in s.execute(
        select(Consent).where(Consent.case_id == case.id, Consent.purpose == PRIMARY_PURPOSE,
                              Consent.status == ConsentStatus.granted)).scalars()}
    return all(p.id in granted for p in live)
