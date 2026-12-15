"""Request schemas for the lifecycle endpoints.

Responsible for: validating every external input at the boundary: closed field sets, enums, UUID person ids.
Must not: hold a rule, default an unknown route fact to a known one, or accept extra fields.
"""
from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.application.case_lifecycle import FactsPatch
from app.application.case_routing import CaseRouteFacts
from app.domain.clocks import DateRange
from app.domain.routing import LandClass, PersonalLaw, SixthSchedule, TribalStatus
from app.domain.suspends import AliveClaim, Recording

MAX_TEXT = 200
MAX_LIST = 100


class Strict(BaseModel):
    """Closed shape: unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class RouteFactsIn(Strict):
    """Route inputs that do not depend on the death date. UNKNOWN values are accepted and refused by the router."""

    state: str = Field(min_length=1, max_length=MAX_TEXT)
    land_class: LandClass
    personal_law: PersonalLaw
    tribal_status: TribalStatus
    sixth_schedule: SixthSchedule

    def to_facts(self) -> CaseRouteFacts:
        """Application form."""
        return CaseRouteFacts(self.state, self.land_class, self.personal_law, self.tribal_status, self.sixth_schedule)


class AllegedRange(Strict):
    """Alleged date of a death: a day, or a range when only a range is known."""

    earliest: date
    latest: date | None = None

    @model_validator(mode="after")
    def _ordered(self) -> "AllegedRange":
        if self.latest is not None and self.latest < self.earliest:
            raise ValueError("latest is before earliest")
        return self

    def to_range(self) -> DateRange:
        """Domain form."""
        return DateRange(self.earliest, self.latest or self.earliest)


class DeathIn(Strict):
    """Record a death; the date may be added later."""

    person_id: UUID
    alleged: AllegedRange | None = None


class DeathDateIn(Strict):
    """Correct a death's alleged date; null clears it."""

    alleged: AllegedRange | None


class AliveClaimIn(Strict):
    """State of a claim that a person recorded as deceased is alive."""

    person_id: UUID
    status: AliveClaim


class RecordingIn(Strict):
    """Whether the office has recorded one person's interest."""

    person_id: UUID
    status: Recording


class FactsIn(Strict):
    """Plain facts to replace. Omitted fields are left alone."""

    heir_ids: list[UUID] | None = Field(default=None, max_length=MAX_LIST)
    in_heir_graph: list[UUID] | None = Field(default=None, max_length=MAX_LIST)
    alive_claims: list[AliveClaimIn] | None = Field(default=None, max_length=MAX_LIST)
    parcel_lineage_open: bool | None = None
    office_return_reasons_open: list[str] | None = Field(default=None, max_length=MAX_LIST)
    heir_recording: list[RecordingIn] | None = Field(default=None, max_length=MAX_LIST)
    alienation_intended: bool | None = None
    has_minor_heir: bool | None = None
    court_permission_on_file: bool | None = None

    def to_patch(self) -> FactsPatch:
        """Application form; ids become strings."""
        def ids(v: list[UUID] | None) -> tuple[str, ...] | None:
            return None if v is None else tuple(str(i) for i in v)
        reasons = self.office_return_reasons_open
        return FactsPatch(
            heir_ids=ids(self.heir_ids), in_heir_graph=ids(self.in_heir_graph),
            alive_claims=None if self.alive_claims is None
            else tuple((str(a.person_id), a.status) for a in self.alive_claims),
            parcel_lineage_open=self.parcel_lineage_open,
            office_return_reasons_open=None if reasons is None else tuple(r[:MAX_TEXT] for r in reasons),
            heir_recording=None if self.heir_recording is None
            else tuple((str(r.person_id), r.status) for r in self.heir_recording),
            alienation_intended=self.alienation_intended, has_minor_heir=self.has_minor_heir,
            court_permission_on_file=self.court_permission_on_file,
        )


class NoticeIn(Strict):
    """Notice served on one listed successor. An unrecognised mode is refused by the domain."""

    heir_id: UUID
    served_on: date
    mode: str = Field(min_length=1, max_length=32)


class ObjectionIn(Strict):
    """An objection filed by one listed successor."""

    heir_id: UUID
    filed_on: date


class ObjectionDecisionIn(Strict):
    """The authority's decision on an open objection."""

    heir_id: UUID
    filed_on: date
    disposed_on: date


class OrderIn(Strict):
    """The authority recorded its order on this date."""

    recorded_on: date


class WithdrawIn(Strict):
    """Reason the claimant withdrew."""

    reason: str = Field(min_length=1, max_length=MAX_TEXT)


class ReferIn(Strict):
    """Where the case was handed."""

    target: str = Field(min_length=1, max_length=MAX_TEXT)
