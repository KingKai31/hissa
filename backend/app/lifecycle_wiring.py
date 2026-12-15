"""Composition root for the lifecycle: loads the rule pack once and builds the per-request service.

Responsible for: reading data/legal exactly once (failing loudly on a malformed pack) and joining the router,
the periods table, the SQL store and the injected clock into a CaseLifecycleService.
Must not: hold a rule, a period value, or any request logic.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from app.application.case_lifecycle import CaseLifecycleService
from app.domain.clock import Clock
from app.domain.periodtable import PeriodTable
from app.domain.router import JurisdictionRouter
from app.infrastructure.lifecycle_store import SqlLifecycleStore
from app.infrastructure.rulepack_loader import load_pack, load_periods

LEGAL_DIR = Path(__file__).resolve().parents[2] / "data" / "legal"


@dataclass(frozen=True)
class LegalContext:
    """The validated rule pack's router and periods."""

    router: JurisdictionRouter
    periods: PeriodTable
    settling_documents: dict[str, str]


@lru_cache(maxsize=1)
def legal_context() -> LegalContext:
    """Load and validate the pack once; raises PackError on anything malformed."""
    pack = load_pack(LEGAL_DIR)
    return LegalContext(JurisdictionRouter(pack), load_periods(LEGAL_DIR, pack), pack.settling_documents())


def lifecycle_service(session: Session, clock: Clock) -> CaseLifecycleService:
    """Service bound to this request's operator-scoped transaction."""
    legal = legal_context()
    store = SqlLifecycleStore(session, session.info["operator_id"])
    return CaseLifecycleService(store, legal.router, legal.periods, clock, legal.settling_documents)
