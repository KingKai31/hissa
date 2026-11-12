"""Nudge policy. The agent proposes who/when/channel; deterministic constraints below always override it.

Constraints (all applied, in this order):
 1. Channel: female heirs only via sakhi / in_person; no cold calls (ivr_call needs prior call consent, else sms).
 2. Spacing: max 1 nudge per heir per 3 days (earliest = last nudge + 72h).
 3. Quiet hours: nothing from 21:00 to 08:00 local; moved to the next 08:00.
Times are naive local (IST) datetimes."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from .schemas import Channel, NudgeProposal

MIN_GAP = timedelta(days=3)
QUIET_START, QUIET_END = 21, 8
FEMALE_OK = {Channel.SAKHI, Channel.IN_PERSON}


@dataclass(frozen=True)
class HeirState:
    id: str
    gender: str  # "M" | "F"
    call_consent: bool = False
    last_nudge: Optional[datetime] = None


@dataclass(frozen=True)
class NudgePlan:
    heir_id: str
    when: datetime
    channel: Channel
    overrides: list[str] = field(default_factory=list)


def _out_of_quiet(t: datetime) -> datetime:
    if t.hour >= QUIET_START:
        return (t + timedelta(days=1)).replace(hour=QUIET_END, minute=0, second=0, microsecond=0)
    if t.hour < QUIET_END:
        return t.replace(hour=QUIET_END, minute=0, second=0, microsecond=0)
    return t


def apply_constraints(p: NudgeProposal, heir: HeirState, now: datetime) -> NudgePlan:
    """Return the compliant plan nearest to the proposal; records every override."""
    ov: list[str] = []
    ch = p.channel
    if heir.gender == "F" and ch not in FEMALE_OK:
        ch = Channel.SAKHI
        ov.append("female_channel")
    if ch == Channel.IVR_CALL and not heir.call_consent:
        ch = Channel.SMS
        ov.append("no_cold_call")
    when = max(p.when, now)
    if heir.last_nudge is not None and when < heir.last_nudge + MIN_GAP:
        when = heir.last_nudge + MIN_GAP
        ov.append("min_gap")
    q = _out_of_quiet(when)
    if q != when:
        when = q
        ov.append("quiet_hours")
    return NudgePlan(heir.id, when, ch, ov)


def is_compliant(plan: NudgePlan, heir: HeirState) -> bool:
    return ((heir.gender != "F" or plan.channel in FEMALE_OK)
            and (plan.channel != Channel.IVR_CALL or heir.call_consent)
            and (heir.last_nudge is None or plan.when >= heir.last_nudge + MIN_GAP)
            and QUIET_END <= plan.when.hour < QUIET_START)
