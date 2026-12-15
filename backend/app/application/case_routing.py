"""Adapter from the lifecycle's RuleSelector port to Stream C's jurisdiction router.

Responsible for: fixing a case's route facts (state, land class, personal law, tribal status,
Sixth Schedule status) and turning a death's alleged date range into a RouteRequest.
Must not: select a rule itself, default any unknown fact, or use the authority-record date.
"""

from dataclasses import dataclass

from app.domain.clocks import DateRange
from app.domain.router import JurisdictionRouter
from app.domain.routing import (
    LandClass,
    PersonalLaw,
    Refused,
    Resolved,
    RouteRequest,
    SixthSchedule,
    TribalStatus,
)


@dataclass(frozen=True)
class CaseRouteFacts:
    """The route inputs that do not depend on the death date."""

    state: str
    land_class: LandClass
    personal_law: PersonalLaw
    tribal_status: TribalStatus
    sixth_schedule: SixthSchedule


class RouterRuleSelector:
    """Implements lifecycle.RuleSelector over a JurisdictionRouter."""

    def __init__(self, router: JurisdictionRouter, facts: CaseRouteFacts) -> None:
        self._router = router
        self._facts = facts

    def select(self, alleged: DateRange | None) -> Resolved | Refused:
        """Resolve the alleged date range; a missing date reaches the router as a missing date."""
        f = self._facts
        if alleged is None:
            start, until = None, None
        else:
            start = alleged.earliest
            until = alleged.latest if alleged.latest != alleged.earliest else None
        return self._router.resolve(
            RouteRequest(
                state=f.state,
                land_class=f.land_class,
                personal_law=f.personal_law,
                tribal_status=f.tribal_status,
                sixth_schedule=f.sixth_schedule,
                alleged_occurred_on=start,
                alleged_occurred_until=until,
            )
        )
