"""Notice-service check: notice and an opportunity to object (KLRA s.129).

Responsible for: deciding whether every heir has been served and whether the
objection window has closed, and listing undisposed objections.
Must not: require consent, treat an objection as a veto, or read the wall clock.
The ServiceMode set (personal, postal, affixed, published) is an ASSUMPTION, not
confirmed against the Karnataka rules. No decision depends on the set being
complete: an unrecognised mode refuses, it never passes or falls through.
An objection is carried to the deciding authority; it never halts other heirs' records.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from .lifecycle_refusals import NO_HEIRS_TO_NOTICE, UNRECOGNISED_SERVICE_MODE, LifecycleRefusal


class ServiceMode(StrEnum):
    """How a notice was served; the set is assumed and unconfirmed."""

    PERSONAL = "personal"
    POSTAL = "postal"
    AFFIXED = "affixed"
    PUBLISHED = "published"


class NoticeStatus(StrEnum):
    """Where notice stands."""

    NOT_SERVED = "not_served"
    WINDOW_OPEN = "window_open"
    WINDOW_CLOSED = "window_closed"


def parse_service_mode(raw: str) -> ServiceMode:
    """Parse an external mode string; an unrecognised value refuses."""
    try:
        return ServiceMode(raw)
    except ValueError:
        raise LifecycleRefusal(UNRECOGNISED_SERVICE_MODE, f"service mode {raw!r} is not recognised") from None


@dataclass(frozen=True)
class NoticeRecord:
    """Proof that one heir was served on a date."""

    heir_id: str
    served_on: date
    mode: ServiceMode


@dataclass(frozen=True)
class Objection:
    """An objection by one heir; disposed_on is set when the authority decides it."""

    heir_id: str
    filed_on: date
    disposed_on: date | None = None


@dataclass(frozen=True)
class NoticeReport:
    """Result of the notice-service check."""

    status: NoticeStatus
    unserved: tuple[str, ...]
    window_ends_on: date | None
    pending_objections: tuple[Objection, ...]


def check_notice_service(
    heir_ids: tuple[str, ...],
    notices: tuple[NoticeRecord, ...],
    objections: tuple[Objection, ...],
    today: date,
    window_days: int,
) -> NoticeReport:
    """Evaluate service and window. The window runs from the last service date."""
    if not heir_ids:
        raise LifecycleRefusal(NO_HEIRS_TO_NOTICE, "no heirs recorded; nothing to serve")
    for n in notices:
        if not isinstance(n.mode, ServiceMode):
            raise LifecycleRefusal(UNRECOGNISED_SERVICE_MODE, f"service mode {n.mode!r} is not recognised")
    served = {n.heir_id for n in notices}
    unserved = tuple(h for h in heir_ids if h not in served)
    pending = tuple(o for o in objections if o.disposed_on is None)
    if unserved:
        return NoticeReport(NoticeStatus.NOT_SERVED, unserved, None, pending)
    last = max(n.served_on for n in notices if n.heir_id in heir_ids)
    ends = last + timedelta(days=window_days)
    status = NoticeStatus.WINDOW_CLOSED if today > ends else NoticeStatus.WINDOW_OPEN
    return NoticeReport(status, (), ends, pending)
