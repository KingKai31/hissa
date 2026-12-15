"""Statutory periods as configured data, never as defaults.

Responsible for: the PeriodSource port (implemented over Stream C's rule-pack
loader, keyed by jurisdiction) and the refusal when a period is absent or malformed.
Must not: hold or assume any number of days. No verified source exists yet for
the Karnataka notice or appeal periods, so an unconfigured period refuses.
"""

from enum import StrEnum
from typing import Protocol

from .lifecycle_refusals import PERIOD_INVALID, PERIOD_NOT_CONFIGURED, LifecycleRefusal


class PeriodKey(StrEnum):
    """Rule-pack keys. Names are proposed to Stream C, which owns the pack schema."""

    NOTICE_OBJECTION_WINDOW_DAYS = "notice_objection_window_days"
    APPEAL_DAYS = "appeal_days"


class PeriodSource(Protocol):
    """Port to the rule-pack loader. Returns None when the pack has no value."""

    def get(self, jurisdiction: str, key: PeriodKey) -> int | None:
        """Return the configured number of days for this jurisdiction, or None."""
        ...


def require_period(source: PeriodSource, jurisdiction: str, key: PeriodKey) -> int:
    """Return a configured positive period, or refuse with a named code."""
    value = source.get(jurisdiction, key)
    if value is None:
        raise LifecycleRefusal(PERIOD_NOT_CONFIGURED, f"{key.value} is not configured for {jurisdiction}")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise LifecycleRefusal(PERIOD_INVALID, f"{key.value} for {jurisdiction} must be a positive integer")
    return value
