"""Date semantics for rule selection and for procedural clocks.

Responsible for: which of an event's five dates feeds which decision.
Rule selection uses the alleged-occurrence date; procedural and limitation
clocks use the authority-record date (an appeal runs from the order).
Must not: fall back from one date to another, or read the wall clock.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from .events import EventDates
from .lifecycle_refusals import CLOCK_NOT_STARTED, LifecycleRefusal


@dataclass(frozen=True)
class DateRange:
    """An alleged date known only to a range; a point date has earliest == latest."""

    earliest: date
    latest: date

    def __post_init__(self) -> None:
        if self.earliest > self.latest:
            raise ValueError("earliest must not be after latest")

    @classmethod
    def point(cls, day: date) -> "DateRange":
        """Build a range for an exactly-known date."""
        return cls(day, day)


def rule_selection_date(dates: EventDates) -> date | None:
    """Return the alleged-occurrence date, the only date rule selection may use."""
    return dates.alleged_occurred_on


def clock_start(dates: EventDates) -> date:
    """Return the authority-record date that starts a procedural clock.

    Refuses when the authority has not recorded the event; never substitutes the
    alleged date, because that would start the clock before the party could know.
    """
    if dates.authority_recorded_on is None:
        raise LifecycleRefusal(CLOCK_NOT_STARTED, "no authority-record date; the clock has not started")
    return dates.authority_recorded_on


def clock_end(dates: EventDates, period_days: int) -> date:
    """Return the last day of a clock of period_days running from the authority record."""
    return clock_start(dates) + timedelta(days=period_days)
