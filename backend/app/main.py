import re
from datetime import date, datetime
from typing import Any, Literal, Optional
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select

import os
from contextlib import asynccontextmanager

from . import case_reads, casework, integration, lifecycle_routes, lifecycle_wiring, output, voice_wiring
from .casework import Refusal
from .models import (
    Case, Channel, ConsentStatus, Event, Person, PersonRole, RelationKind,
)
from .notice_text import reject_fraction_text
from .protections import CHOICES, DEFAULT_CHOICE, PRIMARY_PURPOSE, PURPOSES
from .security import operator_session
from .services import (
    CaseNotFound, IdempotencyMismatch, StaleVersion, create_case, transition,
)
from .statemachine import State, TransitionError
from .infrastructure.logging import configure_logging
from .infrastructure.settings import load_settings
from .interface.correlation import CorrelationIdMiddleware
from .domain.propagation import CycleError
from fastapi.exceptions import RequestValidationError
from .domain.service_errors import ServiceError
from .domain.refusals import RefusalError
from .interface.errors import (
    causal_cycle_response, internal_error_response, refusal_response, service_error_response,
    validation_error_response,
)

class ParcelIn(BaseModel):
    state: Literal["MH", "KA"]
    district: str = Field(min_length=1, max_length=100)
    taluka: str = Field(min_length=1, max_length=100)
    village: str = Field(min_length=1, max_length=100)
    survey_no: str = Field(min_length=1, max_length=50)
    hissa_no: str = Field(min_length=1, max_length=50)
    ulpin: Optional[str] = Field(default=None, max_length=20)


class CaseIn(BaseModel):
    parcel: ParcelIn


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    state: State
    version: int
    parcel: ParcelIn
    fee_eligible: bool
    dlsa_flag: bool
    cool_off_until: Optional[datetime]


class TransitionIn(BaseModel):
    to_state: State
    idempotency_key: str = Field(min_length=1, max_length=200)
    expected_version: int = Field(ge=0)
    payload: dict[str, Any] = Field(default_factory=dict)


class TransitionOut(BaseModel):
    case_id: UUID
    state: State
    version: int


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    seq: int
    type: str
    from_state: Optional[str]
    to_state: str
    version: int
    actor: str
    payload: dict
    created_at: Any
    prev_hash: str = Field(description="Internal-consistency link only; not proof the event was true or untampered.")
    hash: str = Field(description="Internal-consistency digest only; not proof the event was true or untampered.")




# ---- persons / relations / documents / notices / consents schemas -----------------

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PersonIn(Strict):
    """The initiator may submit only name + relation (DPDP). Everything else is the heir's own."""
    name: str = Field(min_length=1, max_length=200)
    relation: str = Field(min_length=1, max_length=50)
    role: Literal["heir", "deceased", "other"] = "heir"

    @field_validator("relation")
    @classmethod
    def _rel(cls, v):
        return v.strip().lower().replace(" ", "_")


class PersonPatch(Strict):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    relation: Optional[str] = Field(default=None, min_length=1, max_length=50)
    listed: Optional[bool] = None
    migrated: Optional[bool] = None
    residence: Optional[str] = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def _any(self):
        if not self.model_fields_set:
            raise ValueError("no fields")
        return self


class ProfileIn(Strict):
    """Filled by the heir's own flow, after their notice is acknowledged."""
    gender: Optional[Literal["F", "M", "O"]] = None
    is_minor: Optional[bool] = None
    alive: Optional[bool] = None
    death_date: Optional[date] = None

    @model_validator(mode="after")
    def _any(self):
        if not self.model_fields_set:
            raise ValueError("no fields")
        return self


class PersonOut(BaseModel):
    id: UUID
    role: PersonRole
    name: str
    relation: Optional[str]
    gender: Optional[str]
    alive: bool
    is_minor: bool
    death_date: Optional[date]
    listed: bool
    migrated: bool = False
    residence: Optional[str] = None


def person_out(p) -> PersonOut:
    return PersonOut(id=p.id, role=p.role, name=p.name_enc, relation=p.relation, gender=p.gender,
                     alive=p.alive, is_minor=p.is_minor, death_date=p.death_date, listed=p.listed,
                     migrated=p.migrated, residence=p.residence)


class RelationIn(Strict):
    from_person_id: UUID
    to_person_id: UUID
    kind: RelationKind


class RelationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    from_person_id: UUID
    to_person_id: UUID
    kind: RelationKind


_BAD_KEY = re.compile(r"aadhaar|aadhar|uidai|\buid\b|otp|\bpin\b", re.I)


class DocumentIn(Strict):
    """Metadata + sha256 only; no file content."""
    type: str = Field(min_length=1, max_length=50)
    sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    source: str = Field(min_length=1, max_length=100)
    meta: Optional[dict[str, Any]] = None

    @field_validator("meta")
    @classmethod
    def _no_ids(cls, v):
        if v and any(_BAD_KEY.search(str(k)) for k in v):
            raise ValueError("Aadhaar/OTP data is never accepted")
        return v


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    type: str
    sha256: str
    source: str


class NoticeIn(Strict):
    channel: Channel
    via_initiator: bool = False
    text: Optional[str] = Field(default=None, max_length=600)  # validated only: no fractions or percentages

    @field_validator("text")
    @classmethod
    def _no_fractions(cls, v):
        return reject_fraction_text(v)


class AckIn(Strict):
    via: Channel
    via_initiator: bool = False


class NoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    person_id: UUID
    channel: str
    via_initiator: bool
    sent_at: datetime
    acknowledged_at: Optional[datetime]


class ConsentIn(Strict):
    person_id: UUID
    purpose: str = PRIMARY_PURPOSE
    decision: Literal["granted", "declined", "undetermined"]
    channel: Optional[Channel] = None
    choice: str = DEFAULT_CHOICE
    safe_word: bool = False
    guardian_person_id: Optional[UUID] = None
    via_initiator: bool = False

    @field_validator("purpose")
    @classmethod
    def _p(cls, v):
        if v not in PURPOSES:
            raise ValueError("unknown purpose")
        return v

    @field_validator("choice")
    @classmethod
    def _c(cls, v):
        if v not in CHOICES:
            raise ValueError("unknown choice")
        return v


class ConfirmIn(Strict):
    token: str = Field(min_length=1, max_length=200)


class ConsentOut(BaseModel):
    id: UUID
    person_id: UUID
    purpose: str
    status: ConsentStatus
    channel: Optional[str]
    choice: str
    revocable: bool
    guardian_person_id: Optional[UUID]
    guardian_conflict: bool
    cool_off_until: Optional[str]
    awaiting_confirmation: bool
    revoked_at: Optional[datetime]
    confirmation_token: Optional[str] = None  # returned once, on creation of a pending grant


def consent_out(c, token: Optional[str] = None) -> ConsentOut:
    r = c.record or {}
    return ConsentOut(
        id=c.id, person_id=c.person_id, purpose=c.purpose, status=c.status,
        channel=c.channel.value if c.channel else None, choice=r.get("choice", DEFAULT_CHOICE),
        revocable=c.revocable, guardian_person_id=c.guardian_person_id,
        guardian_conflict=bool(r.get("guardian_conflict")), cool_off_until=r.get("cool_off_until"),
        awaiting_confirmation=bool(r.get("confirmation")), revoked_at=c.revoked_at,
        confirmation_token=token,
    )


@asynccontextmanager
async def _lifespan(_: FastAPI):
    """Single startup load of settings; a bad configuration stops the process."""
    settings = load_settings(os.environ)
    configure_logging(settings.log_level)
    lifecycle_wiring.legal_context()  # a malformed rule pack stops the process here
    _.state.cors_origin = settings.cors_origin
    yield


class _SingleOriginCORS:
    """CORS for exactly one origin, taken from settings at startup; no origin configured = no CORS headers."""

    def __init__(self, app):
        self._app = app
        self._inner = None

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            origin = scope["app"].state.cors_origin
            if origin and self._inner is None:
                self._inner = CORSMiddleware(
                    self._app, allow_origins=[origin], allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
                    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-API-Key", "X-Correlation-Id"],
                    allow_credentials=True, max_age=600,
                )
            if self._inner is not None:
                return await self._inner(scope, receive, send)
        return await self._app(scope, receive, send)


app = FastAPI(title="Hissa", lifespan=_lifespan, debug=False)
app.state.cors_origin = None
app.add_middleware(_SingleOriginCORS)
app.add_middleware(CorrelationIdMiddleware)
app.add_exception_handler(Exception, internal_error_response)
app.add_exception_handler(CycleError, causal_cycle_response)
app.add_exception_handler(RefusalError, refusal_response)
app.add_exception_handler(ServiceError, service_error_response)
app.add_exception_handler(RequestValidationError, validation_error_response)
app.include_router(integration.router)  # analysis, packet, GET lendability
app.include_router(output.router)  # default pack, gated figure
app.include_router(lifecycle_routes.list_router)
app.include_router(lifecycle_routes.router)  # new lifecycle core, alongside the legacy state machine
app.include_router(case_reads.router)  # GET documents, defects
app.include_router(voice_wiring.voice_router())  # /voice/whatsapp/webhook


@app.get("/health")
def health():
    return {"ok": True}


@app.exception_handler(Refusal)
def _refusal(_: Request, e: Refusal):
    return JSONResponse({"detail": {"code": e.code, "message": str(e)}}, status_code=e.status)


@app.exception_handler(CaseNotFound)
def _nf(_: Request, e: CaseNotFound):
    return JSONResponse({"detail": "case not found"}, status_code=404)


def actor_of(s) -> str:
    return f"operator:{s.info['operator_id']}"


# ---- cases ---------------------------------------------------------------------------

@app.post("/cases", response_model=CaseOut, status_code=201)
def post_case(body: CaseIn, s=Depends(operator_session)):
    return create_case(s, body.parcel.model_dump(), s.info["operator_id"], actor_of(s))


@app.get("/cases/{case_id}", response_model=CaseOut)
def get_case(case_id: UUID, s=Depends(operator_session)):
    case = s.get(Case, case_id)
    if case is None:
        raise HTTPException(404, "case not found")
    return case


@app.post("/cases/{case_id}/transitions", response_model=TransitionOut)
def post_transition(case_id: UUID, body: TransitionIn, s=Depends(operator_session)):
    try:
        return transition(
            s, case_id, body.to_state, body.idempotency_key, body.expected_version,
            actor_of(s), body.payload,
        )
    except CaseNotFound:
        raise HTTPException(404, "case not found")
    except StaleVersion as e:
        raise HTTPException(409, {"code": "stale_version", "current_version": e.current})
    except IdempotencyMismatch:
        raise HTTPException(422, {"code": "idempotency_key_reused"})
    except TransitionError as e:
        raise HTTPException(422, {"code": e.code, "message": str(e)})


@app.get("/cases/{case_id}/events", response_model=list[EventOut])
def get_events(case_id: UUID, s=Depends(operator_session)):
    if s.get(Case, case_id) is None:
        raise HTTPException(404, "case not found")
    return s.execute(select(Event).where(Event.case_id == case_id).order_by(Event.seq)).scalars().all()


# ---- persons / relations / documents -----------------------------------------------------

@app.post("/cases/{case_id}/persons", response_model=PersonOut, status_code=201)
def post_person(case_id: UUID, body: PersonIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return person_out(casework.add_person(s, c, actor_of(s), body.name, body.relation, PersonRole(body.role)))


@app.get("/cases/{case_id}/persons", response_model=list[PersonOut])
def get_persons(case_id: UUID, s=Depends(operator_session)):
    if s.get(Case, case_id) is None:
        raise HTTPException(404, "case not found")
    return [person_out(p) for p in s.execute(select(Person).where(Person.case_id == case_id)).scalars()]


@app.patch("/cases/{case_id}/persons/{person_id}", response_model=PersonOut)
def patch_person(case_id: UUID, person_id: UUID, body: PersonPatch, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return person_out(casework.update_person(
        s, c, actor_of(s), person_id, body.model_dump(exclude_unset=True)))


@app.put("/cases/{case_id}/persons/{person_id}/profile", response_model=PersonOut)
def put_profile(case_id: UUID, person_id: UUID, body: ProfileIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return person_out(casework.set_profile(
        s, c, actor_of(s), person_id, body.model_dump(exclude_unset=True)))


@app.post("/cases/{case_id}/relations", response_model=RelationOut, status_code=201)
def post_relation(case_id: UUID, body: RelationIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return casework.add_relation(s, c, actor_of(s), body.from_person_id, body.to_person_id, body.kind)


@app.post("/cases/{case_id}/documents", response_model=DocumentOut, status_code=201)
def post_document(case_id: UUID, body: DocumentIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return casework.add_document(s, c, actor_of(s), body.type, body.sha256, body.source, body.meta)


# ---- notices ----------------------------------------------------------------------------

@app.post("/cases/{case_id}/persons/{person_id}/notices", response_model=NoticeOut, status_code=201)
def post_notice(case_id: UUID, person_id: UUID, body: NoticeIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return casework.send_notice(s, c, actor_of(s), person_id, body.channel.value, body.via_initiator)


@app.post("/cases/{case_id}/notices/{notice_id}/acknowledge", response_model=NoticeOut)
def post_ack(case_id: UUID, notice_id: UUID, body: AckIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return casework.acknowledge_notice(s, c, actor_of(s), notice_id, body.via.value, body.via_initiator)


# ---- consents ---------------------------------------------------------------------------

@app.post("/cases/{case_id}/consents", response_model=ConsentOut, status_code=201)
def post_consent(case_id: UUID, body: ConsentIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    consent, token = casework.create_consent(
        s, c, actor_of(s), body.person_id, body.purpose, body.decision,
        body.channel.value if body.channel else None, body.choice, body.safe_word,
        body.guardian_person_id, body.via_initiator)
    return consent_out(consent, token)


@app.post("/cases/{case_id}/consents/{consent_id}/confirm", response_model=ConsentOut)
def post_confirm(case_id: UUID, consent_id: UUID, body: ConfirmIn, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return consent_out(casework.confirm_consent(s, c, actor_of(s), consent_id, body.token))


@app.post("/cases/{case_id}/consents/{consent_id}/revoke", response_model=ConsentOut)
def post_revoke(case_id: UUID, consent_id: UUID, s=Depends(operator_session)):
    c = casework.lock_case(s, case_id)
    return consent_out(casework.revoke_consent(s, c, actor_of(s), consent_id))


@app.get("/cases/{case_id}/consents", response_model=list[ConsentOut])
def get_consents(case_id: UUID, s=Depends(operator_session)):
    if s.get(Case, case_id) is None:
        raise HTTPException(404, "case not found")
    return [consent_out(c) for c in casework.list_consents(s, case_id)]


# ---- metrics (aggregates over the caller's own cases only) ---------------------------------

@app.get("/metrics/women-retention")
def get_women_retention(s=Depends(operator_session)):
    return casework.women_retention(s)
