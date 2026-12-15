"""Router request and outcome types.

Responsible for: the typed shape of a routing request and of a routed-or-refused outcome.
Must not: resolve, default, or fall back to any statute.
"""
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.domain.refusals import Refusal
from app.domain.rulepack import Provision


class LandClass(StrEnum):
    """Land class for the route."""

    AGRICULTURAL = "AGRICULTURAL"
    NON_AGRICULTURAL = "NON_AGRICULTURAL"
    UNKNOWN = "UNKNOWN"


class PersonalLaw(StrEnum):
    """Personal law of the deceased."""

    HINDU = "HINDU"
    MUSLIM = "MUSLIM"
    CHRISTIAN = "CHRISTIAN"
    PARSI = "PARSI"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class TribalStatus(StrEnum):
    """Scheduled Tribe status. UNKNOWN is a refusal condition, never 'not tribal'."""

    NOT_SCHEDULED_TRIBE = "NOT_SCHEDULED_TRIBE"
    SCHEDULED_TRIBE = "SCHEDULED_TRIBE"
    UNKNOWN = "UNKNOWN"


class SixthSchedule(StrEnum):
    """Whether the land lies in a Sixth Schedule autonomous area."""

    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"


PROPERTY_CHARACTER_UNDETERMINED = "UNDETERMINED"


@dataclass(frozen=True)
class RouteRequest:
    """Inputs to the router. alleged_occurred_on selects the rule; authority_record_date only anchors clocks.

    asserted_property_character is a lay assertion (e.g. "ancestral"); it is carried so it can be
    recorded as disregarded and never influences rule selection (Chander Sen (1986) 3 SCC 567).
    """

    state: str
    land_class: LandClass
    personal_law: PersonalLaw
    tribal_status: TribalStatus
    sixth_schedule: SixthSchedule
    alleged_occurred_on: date | None
    alleged_occurred_until: date | None = None
    authority_record_date: date | None = None
    asserted_property_character: str | None = None


@dataclass(frozen=True)
class Resolved:
    """Exactly one rule module selected."""

    module_id: str
    record_ids: tuple[str, ...]
    negative_finding_ids: tuple[str, ...]
    date_keyed: tuple[tuple[str, Provision], ...]
    parked_unverified: tuple[tuple[str, str], ...]
    rule_selection_date: date
    limitation_clock_anchor: date | None
    property_character: str
    lay_property_assertion_disregarded: bool


@dataclass(frozen=True)
class Refused:
    """Refusal; primary is the first of refusals in gate order (display only, not a priority fallback)."""

    refusals: tuple[Refusal, ...]

    @property
    def primary(self) -> Refusal:
        """First refusal for display."""
        return self.refusals[0]
