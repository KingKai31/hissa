"""Read endpoints for a case's documents and defects.

Responsible for: the operator-scoped queries behind the two screens.
Must not: write anything, or repeat a free-text message from another layer to the client.
"""
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import ValidationError
from sqlalchemy import select

from . import assemble, paths  # noqa: F401
from .application import case_reads_view as view
from .domain.service_errors import case_not_found
from .models import Case, StallCodeRow
from .security import operator_session

from hissa_case.stall import classify  # isort: skip

router = APIRouter(prefix="/cases/{case_id}", tags=["case reads"])


def _case(s: Any, case_id: UUID) -> Case:
    q = select(Case).where(Case.id == case_id, Case.operator_id == s.info["operator_id"])
    case = s.execute(q).scalar_one_or_none()
    if case is None:
        raise case_not_found()
    return case


@router.get("/documents")
def list_documents(case_id: UUID, s=Depends(operator_session)) -> dict[str, Any]:  # noqa: B008
    """Documents oldest first, each with its signature state and unaccepted proposals."""
    _case(s, case_id)
    out = []
    for d in assemble.documents(s, case_id):
        state, basis = view.signature(d.meta)
        out.append({"id": str(d.id), "type": d.type, "sha256": d.sha256, "added_at": d.created_at.isoformat(),
                    "signature_state": state, "signature_basis": basis,
                    "unaccepted_proposals": view.proposals(d.meta)})
    return {"case_id": str(case_id), "documents": out}


@router.get("/defects")
def list_defects(case_id: UUID, s=Depends(operator_session)) -> dict[str, Any]:  # noqa: B008
    """Defects found now, plus recorded ones. `assessed` false means the check could not run."""
    case = _case(s, case_id)
    evidence: dict[str, int] = {}
    not_assessed = None
    try:
        evidence = {c.code: len(c.evidence) for c in classify(assemble.build_case_input(s, case)[0])}
    except assemble.Incomplete as e:
        not_assessed = view.NOT_ASSESSED_REASONS.get(e.code, view.NOT_ASSESSED_DEFAULT)
    except ValidationError:
        not_assessed = view.NOT_ASSESSED_DEFAULT
    rows = s.execute(select(StallCodeRow).where(StallCodeRow.case_id == case_id)).scalars().all()
    out = []
    for code, reason in view.DEFECT_REASONS.items():
        mine = [r for r in rows if r.code.value == code]
        if code not in evidence and not mine:
            continue
        is_open = code in evidence or any(r.resolved_at is None for r in mine)
        out.append({"code": code, "reason": reason, "status": "open" if is_open else "settled",
                    "settled_at": None if is_open else max(r.resolved_at for r in mine).isoformat(),
                    "evidence_count": evidence.get(code, 0)})
    return {"case_id": str(case_id), "assessed": not_assessed is None,
            "not_assessed": None if not_assessed is None
            else {"code": view.NOT_ASSESSED_CODE, "reason": not_assessed},
            "defects": out}
