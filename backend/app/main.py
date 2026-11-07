from typing import Any, Literal, Optional
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from .db import get_sessionmaker
from .models import Case, Event
from .services import (
    CaseNotFound, IdempotencyMismatch, StaleVersion, create_case, transition,
)
from .statemachine import State, TransitionError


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
    operator_id: Optional[UUID] = None


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    state: State
    version: int
    parcel: ParcelIn


class TransitionIn(BaseModel):
    to_state: State
    idempotency_key: str = Field(min_length=1, max_length=200)
    expected_version: int = Field(ge=0)
    actor: str = Field(default="operator", max_length=100)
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
    prev_hash: str
    hash: str


def get_session():
    with get_sessionmaker().begin() as s:  # commit on success, rollback on error
        yield s


app = FastAPI(title="Hissa")


@app.post("/cases", response_model=CaseOut, status_code=201)
def post_case(body: CaseIn, s=Depends(get_session)):
    return create_case(s, body.parcel.model_dump(), body.operator_id)


@app.get("/cases/{case_id}", response_model=CaseOut)
def get_case(case_id: UUID, s=Depends(get_session)):
    case = s.get(Case, case_id)
    if case is None:
        raise HTTPException(404, "case not found")
    return case


@app.post("/cases/{case_id}/transitions", response_model=TransitionOut)
def post_transition(case_id: UUID, body: TransitionIn, s=Depends(get_session)):
    try:
        return transition(
            s, case_id, body.to_state, body.idempotency_key, body.expected_version,
            body.actor, body.payload,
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
def get_events(case_id: UUID, s=Depends(get_session)):
    if s.get(Case, case_id) is None:
        raise HTTPException(404, "case not found")
    return s.execute(select(Event).where(Event.case_id == case_id).order_by(Event.seq)).scalars().all()
