"""HTTP routes that drive the new lifecycle core, alongside the legacy state machine.

Responsible for: parsing requests with the boundary schemas and calling CaseLifecycleService.
Must not: hold a business rule, touch cases.state, or return a traceback; failures reach the
handlers in interface/errors as code, reason and correlation id.
"""
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.application.case_lifecycle import CaseLifecycleService
from app.domain.clock import Clock
from app.interface.lifecycle_schemas import (
    DeathDateIn,
    DeathIn,
    FactsIn,
    NoticeIn,
    ObjectionDecisionIn,
    ObjectionIn,
    OrderIn,
    ReferIn,
    RouteFactsIn,
    WithdrawIn,
)
from app.interface.pack_json import pack_to_json
from app.lifecycle_wiring import lifecycle_service
from app.models import Case
from app.output import build_pack, get_clock
from app.security import operator_session

router = APIRouter(prefix="/cases/{case_id}/lifecycle", tags=["lifecycle"])
list_router = APIRouter(tags=["lifecycle"])
DEFAULT_LIST_LIMIT = 100
MAX_LIST_LIMIT = 200
SUMMARY_KEYS = ("phase", "terminal", "held", "open_suspends", "blocked_actions")


def get_service(s=Depends(operator_session), clock: Clock = Depends(get_clock)) -> CaseLifecycleService:  # noqa: B008
    """Per-request service over the operator's own transaction."""
    return lifecycle_service(s, clock)


SERVICE = Depends(get_service)


@router.get("")
def get_state(case_id: UUID, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Lifecycle state, open suspends with readable reasons, and what the next step needs."""
    return svc.state(case_id)


@router.put("/route-facts")
def put_route_facts(case_id: UUID, body: RouteFactsIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Record the route inputs; every dated death is re-routed."""
    return svc.set_route_facts(case_id, body.to_facts())


@router.post("/deaths")
def post_death(case_id: UUID, body: DeathIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Record a death and route it."""
    alleged = None if body.alleged is None else body.alleged.to_range()
    return svc.add_death(case_id, str(body.person_id), alleged)


@router.put("/deaths/{person_id}/date")
def put_death_date(
    case_id: UUID, person_id: UUID, body: DeathDateIn, svc: CaseLifecycleService = SERVICE
) -> dict[str, Any]:
    """Correct a death date; the rule is selected again."""
    alleged = None if body.alleged is None else body.alleged.to_range()
    return svc.correct_death_date(case_id, str(person_id), alleged)


@router.patch("/facts")
def patch_facts(case_id: UUID, body: FactsIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Replace plain facts (successors, family-tree links, recordings, flags)."""
    return svc.patch_facts(case_id, body.to_patch())


@router.post("/notices")
def post_notice(case_id: UUID, body: NoticeIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Record service of notice."""
    return svc.record_notice(case_id, str(body.heir_id), body.served_on, body.mode)


@router.post("/objections")
def post_objection(case_id: UUID, body: ObjectionIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Record an objection."""
    return svc.record_objection(case_id, str(body.heir_id), body.filed_on)


@router.post("/objections/decision")
def post_objection_decision(
    case_id: UUID, body: ObjectionDecisionIn, svc: CaseLifecycleService = SERVICE
) -> dict[str, Any]:
    """Record the authority's decision on an objection."""
    return svc.dispose_objection(case_id, str(body.heir_id), body.filed_on, body.disposed_on)


@router.post("/order")
def post_order(case_id: UUID, body: OrderIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Record the authority's order; the appeal clock runs from here."""
    return svc.record_order(case_id, body.recorded_on)


@router.post("/appeal-resolved")
def post_appeal_resolved(case_id: UUID, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Mark any appeal finally resolved."""
    return svc.resolve_appeal(case_id)


@router.post("/advance")
def post_advance(case_id: UUID, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Move to the next phase, or refuse with the blocking suspends or missing period."""
    return svc.advance(case_id)


@router.post("/withdraw")
def post_withdraw(case_id: UUID, body: WithdrawIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Claimant withdraws; terminal."""
    return svc.withdraw(case_id, body.reason)


@router.post("/refer")
def post_refer(case_id: UUID, body: ReferIn, svc: CaseLifecycleService = SERVICE) -> dict[str, Any]:
    """Hand to legal aid or a court; terminal."""
    return svc.refer(case_id, body.target)


@router.get("/pack")
def get_lifecycle_pack(case_id: UUID, s=Depends(operator_session), svc: CaseLifecycleService = SERVICE,  # noqa: B008
                       clock: Clock = Depends(get_clock)) -> dict[str, Any]:  # noqa: B008
    """The default pack (no figure) with the lifecycle summary beside it, so a paused case says why."""
    view = svc.state(case_id)
    case = s.get(Case, case_id)
    return {"pack": pack_to_json(build_pack(s, case, clock.now())),
            "lifecycle": {k: view[k] for k in SUMMARY_KEYS}}


@list_router.get("/cases")
def list_cases(
    limit: int = Query(DEFAULT_LIST_LIMIT, ge=1, le=MAX_LIST_LIMIT),
    s=Depends(operator_session),  # noqa: B008
    clock: Clock = Depends(get_clock),  # noqa: B008
) -> list[dict[str, Any]]:
    """The caller's cases: id, jurisdiction, lifecycle state, and whether anything is open."""
    return lifecycle_service(s, clock).list_cases(limit)
