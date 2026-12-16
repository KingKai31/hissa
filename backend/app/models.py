import enum
import uuid
from datetime import date, datetime
from typing import Optional

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .crypto import EncryptedString
from .statemachine import State


class Base(DeclarativeBase):
    pass


class StallCode(str, enum.Enum):
    migrant_heir = "migrant_heir"
    daughter_not_listed = "daughter_not_listed"
    objection_risk = "objection_risk"
    name_mismatch = "name_mismatch"
    multi_generation = "multi_generation"
    tenure_flag = "tenure_flag"
    pacs_dues_nominee = "pacs_dues_nominee"


class ConsentStatus(str, enum.Enum):
    pending = "pending"
    granted = "granted"
    declined = "declined"
    revoked = "revoked"
    undetermined = "undetermined"


class Channel(str, enum.Enum):
    ivr = "ivr"
    whatsapp = "whatsapp"
    in_person = "in_person"
    sms = "sms"
    sakhi = "sakhi"


class PersonRole(str, enum.Enum):
    deceased = "deceased"
    heir = "heir"
    other = "other"


class RelationKind(str, enum.Enum):
    parent_of = "parent_of"  # from_person is parent of to_person
    spouse_of = "spouse_of"


def _enum(e, name):
    return sa.Enum(
        e, name=name, native_enum=False, length=32, create_constraint=True,
        values_callable=lambda x: [i.value for i in x],
    )


def _uuid():
    return mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)


def _now():
    return mapped_column(sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


class Operator(Base):
    __tablename__ = "operators"
    id: Mapped[uuid.UUID] = _uuid()
    name_enc: Mapped[str] = mapped_column(EncryptedString)
    phone_enc: Mapped[Optional[str]] = mapped_column(EncryptedString)
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = _now()


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[uuid.UUID] = _uuid()
    state: Mapped[State] = mapped_column(_enum(State, "case_state"), default=State.DRAFT)
    version: Mapped[int] = mapped_column(default=0)
    operator_id: Mapped[Optional[uuid.UUID]] = mapped_column(sa.ForeignKey("operators.id"))
    created_at: Mapped[datetime] = _now()
    fee_eligible: Mapped[bool] = mapped_column(default=True, server_default=sa.true())
    dlsa_flag: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    cool_off_until: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))
    erased_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))
    women_baseline: Mapped[Optional[int]]
    women_at_packet: Mapped[Optional[int]]
    women_at_certification: Mapped[Optional[int]]
    # New lifecycle core state, alongside (never replacing) `state`. NULL until first driven. Issue #26 owns cutover.
    lifecycle: Mapped[Optional[dict]] = mapped_column(JSONB)
    parcel: Mapped[Optional["Parcel"]] = relationship(uselist=False, back_populates="case")


class Parcel(Base):
    __tablename__ = "parcels"
    __table_args__ = (sa.CheckConstraint("state IN ('MH','KA')", name="parcel_state"),)
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), unique=True)
    state: Mapped[str] = mapped_column(sa.String(2))
    district: Mapped[str] = mapped_column(sa.String(100))
    taluka: Mapped[str] = mapped_column(sa.String(100))
    village: Mapped[str] = mapped_column(sa.String(100))
    survey_no: Mapped[str] = mapped_column(sa.String(50))
    hissa_no: Mapped[str] = mapped_column(sa.String(50))
    ulpin: Mapped[Optional[str]] = mapped_column(sa.String(20))
    case: Mapped[Case] = relationship(back_populates="parcel")


class Person(Base):
    """No Aadhaar or OTP fields by design."""

    __tablename__ = "persons"
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    role: Mapped[PersonRole] = mapped_column(_enum(PersonRole, "person_role"), default=PersonRole.heir)
    name_enc: Mapped[str] = mapped_column(EncryptedString)
    relation: Mapped[Optional[str]] = mapped_column(sa.String(50))
    gender: Mapped[Optional[str]] = mapped_column(sa.String(20))
    alive: Mapped[bool] = mapped_column(default=True)
    death_date: Mapped[Optional[date]]
    is_minor: Mapped[bool] = mapped_column(default=False)
    listed: Mapped[bool] = mapped_column(default=True, server_default=sa.true())
    migrated: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    residence: Mapped[Optional[str]] = mapped_column(sa.String(100))


class Relation(Base):
    __tablename__ = "relations"
    __table_args__ = (sa.UniqueConstraint("from_person_id", "to_person_id", "kind"),)
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    from_person_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("persons.id"))
    to_person_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("persons.id"))
    kind: Mapped[RelationKind] = mapped_column(_enum(RelationKind, "relation_kind"))


class Document(Base):
    """Metadata only; no file blobs."""

    __tablename__ = "documents"
    __table_args__ = (sa.CheckConstraint("char_length(sha256) = 64", name="document_sha256_len"),)
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    type: Mapped[str] = mapped_column(sa.String(50))
    sha256: Mapped[str] = mapped_column(sa.String(64))
    source: Mapped[str] = mapped_column(sa.String(100))
    meta: Mapped[Optional[dict]] = mapped_column("metadata", sa.JSON)
    created_at: Mapped[datetime] = _now()


class Consent(Base):
    """One row per (person, purpose). Free-form details live in `record` (JSON)."""

    __tablename__ = "consents"
    __table_args__ = (sa.UniqueConstraint("person_id", "purpose", name="uq_consents_person_purpose"),)
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    person_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("persons.id"))
    purpose: Mapped[str] = mapped_column(sa.String(50), default="succession_processing",
                                         server_default="succession_processing")
    guardian_person_id: Mapped[Optional[uuid.UUID]] = mapped_column(sa.ForeignKey("persons.id"))
    status: Mapped[ConsentStatus] = mapped_column(
        _enum(ConsentStatus, "consent_status"), default=ConsentStatus.pending
    )
    channel: Mapped[Optional[Channel]] = mapped_column(_enum(Channel, "consent_channel"))
    revocable: Mapped[bool] = mapped_column(default=True)
    record: Mapped[Optional[dict]] = mapped_column(sa.JSON)
    created_at: Mapped[datetime] = _now()
    revoked_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))


class StallCodeRow(Base):
    __tablename__ = "stall_codes"
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    code: Mapped[StallCode] = mapped_column(_enum(StallCode, "stall_code"))
    raised_at: Mapped[datetime] = _now()
    resolved_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))


class Packet(Base):
    __tablename__ = "packets"
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(sa.String(50))  # e.g. e-Hakk (MH), Pauti Khate (KA)
    status: Mapped[str] = mapped_column(sa.String(30), default="draft")
    content_sha256: Mapped[Optional[str]] = mapped_column(sa.String(64))
    meta: Mapped[Optional[dict]] = mapped_column("metadata", sa.JSON)
    created_at: Mapped[datetime] = _now()


class Event(Base):
    """Case event log. hash = sha256(prev_hash + canonical(row)).

The chain shows only that this database's own rows were not edited after the fact by
someone who did not also recompute the chain. It does not show that any event was true,
who really acted, or that the record was never altered by its holder."""

    __tablename__ = "events"
    __table_args__ = (
        sa.UniqueConstraint("case_id", "seq"),
        sa.UniqueConstraint("case_id", "idempotency_key"),
    )
    id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True, autoincrement=True)
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    seq: Mapped[int]
    type: Mapped[str] = mapped_column(sa.String(50))
    from_state: Mapped[Optional[str]] = mapped_column(sa.String(32))
    to_state: Mapped[str] = mapped_column(sa.String(32))
    version: Mapped[int]
    actor: Mapped[str] = mapped_column(sa.String(100))
    payload: Mapped[dict] = mapped_column(sa.JSON)
    idempotency_key: Mapped[Optional[str]] = mapped_column(sa.String(200))
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    prev_hash: Mapped[str] = mapped_column(sa.String(64))
    hash: Mapped[str] = mapped_column(sa.String(64))


class Outbox(Base):
    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(sa.ForeignKey("events.id"), unique=True)
    topic: Mapped[str] = mapped_column(sa.String(100))
    payload: Mapped[dict] = mapped_column(sa.JSON)
    created_at: Mapped[datetime] = _now()
    delivered_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))
    last_error: Mapped[Optional[str]] = mapped_column(sa.String(200))


class Notice(Base):
    """Per-heir notice. Women heirs: channel must be sakhi/in_person, never the initiator."""

    __tablename__ = "notices"
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    person_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("persons.id"), index=True)
    channel: Mapped[str] = mapped_column(sa.String(32))
    via_initiator: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    sent_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class ApiKey(Base):
    """Only the sha256 of the key is stored."""

    __tablename__ = "api_keys"
    id: Mapped[uuid.UUID] = _uuid()
    operator_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("operators.id"))
    key_hash: Mapped[str] = mapped_column(sa.String(64), unique=True)
    role: Mapped[str] = mapped_column(sa.String(20), default="operator", server_default="operator")
    created_at: Mapped[datetime] = _now()
    revoked_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))


class CaseAccess(Base):
    """Explicit grant: a lender key may read a case's lendability card only while a live row exists."""

    __tablename__ = "case_access"
    __table_args__ = (sa.UniqueConstraint("case_id", "lender_id", name="uq_case_access"),)
    id: Mapped[uuid.UUID] = _uuid()
    case_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("cases.id"), index=True)
    lender_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("operators.id"), index=True)
    granted_by: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("operators.id"))
    granted_at: Mapped[datetime] = _now()
    revoked_at: Mapped[Optional[datetime]] = mapped_column(sa.DateTime(timezone=True))
