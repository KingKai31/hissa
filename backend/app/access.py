"""Lender case sharing: the case's operator grants/revokes a lender key's access to one case's card."""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from .audit import append_event
from .db import get_sessionmaker
from .models import ApiKey, Case, CaseAccess
from .security import operator_session

router = APIRouter()


class GrantIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lender_id: UUID


class AccessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    case_id: UUID
    lender_id: UUID
    granted_at: datetime
    revoked_at: Optional[datetime]


def has_access(s, case_id: UUID, lender_id: UUID) -> bool:
    return s.execute(
        select(CaseAccess.id).where(CaseAccess.case_id == case_id, CaseAccess.lender_id == lender_id,
                                    CaseAccess.revoked_at.is_(None))
    ).first() is not None


def _is_lender(lender_id: UUID) -> bool:
    """api_keys is not readable by the RLS role, so check in a separate owner-level transaction."""
    with get_sessionmaker().begin() as o:
        return o.execute(
            select(ApiKey.id).where(ApiKey.operator_id == lender_id, ApiKey.role == "lender",
                                    ApiKey.revoked_at.is_(None))
        ).first() is not None


def _audit(s, case: Case, type_: str, lender_id: UUID) -> None:
    append_event(s, case.id, type_, case.state.value, case.state.value, case.version,
                 f"operator:{s.info['operator_id']}", {"lender_id": str(lender_id)})


def _own_case(s, case_id: UUID) -> Case:
    # RLS limits this to the caller's own cases; anything else is a 404.
    c = s.execute(select(Case).where(Case.id == case_id).with_for_update()).scalar_one_or_none()
    if c is None:
        raise HTTPException(404, "case not found")
    return c


@router.post("/cases/{case_id}/access", response_model=AccessOut, status_code=201)
def grant(case_id: UUID, body: GrantIn, s=Depends(operator_session)):
    case = _own_case(s, case_id)
    if not _is_lender(body.lender_id):
        raise HTTPException(404, "lender not found")
    row = s.execute(select(CaseAccess).where(CaseAccess.case_id == case_id,
                                             CaseAccess.lender_id == body.lender_id)).scalar_one_or_none()
    if row is None:
        row = CaseAccess(case_id=case_id, lender_id=body.lender_id, granted_by=s.info["operator_id"])
        s.add(row)
    elif row.revoked_at is not None:
        row.revoked_at, row.granted_by = None, s.info["operator_id"]
        row.granted_at = datetime.now(timezone.utc)
    else:
        return row  # already granted: idempotent
    s.flush()
    _audit(s, case, "access_granted", body.lender_id)
    return row


@router.get("/cases/{case_id}/access", response_model=list[AccessOut])
def list_access(case_id: UUID, s=Depends(operator_session)):
    _own_case(s, case_id)
    return s.execute(select(CaseAccess).where(CaseAccess.case_id == case_id)
                     .order_by(CaseAccess.granted_at)).scalars().all()


@router.delete("/cases/{case_id}/access/{lender_id}", response_model=AccessOut)
def revoke(case_id: UUID, lender_id: UUID, s=Depends(operator_session)):
    case = _own_case(s, case_id)
    row = s.execute(select(CaseAccess).where(CaseAccess.case_id == case_id,
                                             CaseAccess.lender_id == lender_id)).scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "no such grant")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        s.flush()
        _audit(s, case, "access_revoked", lender_id)
    return row
