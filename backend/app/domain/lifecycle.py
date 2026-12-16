"""Case lifecycle: phases, scoped suspends, kept terminal exits, rule re-selection.

Responsible for: pure transitions over an immutable Case, automatic resume by
re-evaluating suspend predicates, and re-running rule selection when a death
date is corrected.
Must not: implement rule selection or the evidence algebra (it calls a
RuleSelector port), perform I/O, or read the wall clock.
"""

from dataclasses import dataclass, replace
from datetime import date
from typing import Protocol

from .clocks import DateRange
from .phases import ACTION_FOR_TARGET, FORWARD, TERMINAL, Action, Phase, reached
from .refusals import RefusalCode, refuse
from .routing import Refused, Resolved
from .suspends import SPEC_BY_KIND, CaseFacts, DeathFact, EvalContext, SuspendKind, open_kinds

# Refusals no later fact in this file can lift: the law itself excludes the case.
PERMANENT_REFUSAL_CODES = frozenset(
    {
        RefusalCode.SCHEDULED_TRIBE_EXCLUDED,
        RefusalCode.SIXTH_SCHEDULE_BARRED,
        RefusalCode.ART_371A_NAGALAND,
        RefusalCode.ART_371G_MIZORAM,
        RefusalCode.GOA_CIVIL_CODE_ROUTE,
    }
)


RouteOutcome = Resolved | Refused


class RuleSelector(Protocol):
    """Port to the jurisdiction router (Stream C). Takes the alleged-occurrence range only."""

    def select(self, alleged: DateRange | None) -> RouteOutcome:
        """Resolve a death date range to one rule module, or refuse."""
        ...


@dataclass(frozen=True)
class HistoryEntry:
    """Append-only record of what changed and when."""

    on: date
    kind: str
    detail: str


@dataclass(frozen=True)
class Case:
    """Immutable case aggregate. Terminal phases are never left."""

    phase: Phase = Phase.INTAKE
    open_suspends: tuple[SuspendKind, ...] = ()
    pack_stale: bool = False
    history: tuple[HistoryEntry, ...] = ()
    terminal_reason: str | None = None


def blocked_by(case: Case, action: Action) -> tuple[SuspendKind, ...]:
    """Open suspends whose scope covers the action."""
    return tuple(k for k in case.open_suspends if action in SPEC_BY_KIND[k].blocks)


def reconcile(case: Case, facts: CaseFacts, ctx: EvalContext) -> Case:
    """Re-evaluate every predicate: open new suspends, resume satisfied ones, mark packs stale."""
    if case.phase in TERMINAL:
        return case
    now = open_kinds(facts, replace(ctx, phase=case.phase))
    opened = tuple(k for k in now if k not in case.open_suspends)
    resumed = tuple(k for k in case.open_suspends if k not in now)
    entries = tuple(HistoryEntry(ctx.today, "suspend_opened", k.value) for k in opened) + tuple(
        HistoryEntry(ctx.today, "suspend_resumed", k.value) for k in resumed
    )
    stale = case.pack_stale or (
        reached(case.phase, Phase.PACKET_READY)
        and any(Action.BUILD_PACK in SPEC_BY_KIND[k].blocks or Action.ADVANCE in SPEC_BY_KIND[k].blocks for k in opened)
    )
    return replace(case, open_suspends=now, history=case.history + entries, pack_stale=stale)


def _require_live(case: Case) -> None:
    if case.phase in TERMINAL:
        raise refuse(RefusalCode.CASE_TERMINAL, f"case is {case.phase.value}; open a new case")


def can(case: Case, facts: CaseFacts, ctx: EvalContext, action: Action) -> bool:
    """Whether the action is currently permitted (after reconciling)."""
    live = reconcile(case, facts, ctx)
    return live.phase not in TERMINAL and not blocked_by(live, action)


def advance(case: Case, facts: CaseFacts, ctx: EvalContext) -> Case:
    """Move to the next phase if no open suspend blocks it; otherwise refuse naming the suspends."""
    _require_live(case)
    live = reconcile(case, facts, ctx)
    target = FORWARD.get(live.phase)
    if target is None:
        raise refuse(RefusalCode.INVALID_TRANSITION, f"no forward move from {live.phase.value}")
    action = ACTION_FOR_TARGET.get(target)
    blocking = blocked_by(live, Action.ADVANCE) + (blocked_by(live, action) if action else ())
    if blocking:
        raise refuse(RefusalCode.CASE_SUSPENDED, "blocked by: " + ", ".join(k.value for k in dict.fromkeys(blocking)))
    if target is Phase.NOTICE and not facts.heir_ids:
        raise refuse(RefusalCode.INVALID_TRANSITION, "no family members recorded")
    if target is Phase.ORDER_RECORDED and facts.order_recorded_on is None:
        raise refuse(RefusalCode.INVALID_TRANSITION, "no order recorded")
    entry = HistoryEntry(ctx.today, "advanced", target.value)
    stale = False if target is Phase.PACKET_READY else live.pack_stale
    moved = replace(live, phase=target, history=live.history + (entry,), pack_stale=stale)
    return reconcile(moved, facts, ctx)


def _exit(case: Case, phase: Phase, reason: str, today: date) -> Case:
    _require_live(case)
    if not reason.strip():
        raise refuse(RefusalCode.INVALID_TRANSITION, "a reason is required")
    entry = HistoryEntry(today, "terminal", f"{phase.value}: {reason}")
    return replace(case, phase=phase, open_suspends=(), history=case.history + (entry,), terminal_reason=reason)


def withdraw(case: Case, reason: str, today: date) -> Case:
    """Claimant withdraws."""
    return _exit(case, Phase.WITHDRAWN, reason, today)


def refer(case: Case, target: str, today: date) -> Case:
    """Hand the case to legal aid or a court."""
    return _exit(case, Phase.REFERRED, target, today)


def refuse_permanently(case: Case, code: RefusalCode, today: date) -> Case:
    """Terminal refusal, only for codes that no later fact can change."""
    if code not in PERMANENT_REFUSAL_CODES:
        raise refuse(RefusalCode.NOT_A_PERMANENT_REFUSAL, f"{code.value} is a suspend, not a terminal refusal")
    return _exit(case, Phase.REFUSED, code.value, today)


@dataclass(frozen=True)
class Reselection:
    """Result of correcting a death date."""

    case: Case
    facts: CaseFacts
    previous_rule: str | None
    new_rule: str | None


def correct_death_date(
    case: Case, facts: CaseFacts, person_id: str, alleged: DateRange | None, selector: RuleSelector, ctx: EvalContext
) -> Reselection:
    """Replace a death's alleged date and re-run rule selection; never keep the old rule."""
    _require_live(case)
    if not any(d.person_id == person_id for d in facts.deaths):
        raise refuse(RefusalCode.INVALID_TRANSITION, "unknown person")
    deaths = tuple(replace(d, alleged=alleged) if d.person_id == person_id else d for d in facts.deaths)
    previous = dict(facts.governing_rules).get(person_id)
    outcome = selector.select(alleged)
    kept = tuple((p, r) for p, r in facts.governing_rules if p != person_id)
    new_rule: str | None = None
    if isinstance(outcome, Resolved):
        new_rule = outcome.module_id
        kept = kept + ((person_id, new_rule),)
    new_facts = replace(facts, deaths=deaths, governing_rules=kept)
    detail = (
        f"{person_id}: {previous} -> {new_rule}"
        if isinstance(outcome, Resolved)
        else (f"{person_id}: {previous} -> refused({outcome.primary.code.value})")
    )
    note = HistoryEntry(ctx.today, "death_date_corrected", detail)
    updated = reconcile(replace(case, history=case.history + (note,)), new_facts, ctx)
    return Reselection(updated, new_facts, previous, new_rule)


def add_death(facts: CaseFacts, person_id: str, alleged: DateRange | None) -> CaseFacts:
    """Record a further death mid-process; it enters with no heir graph and no rule yet."""
    if any(d.person_id == person_id for d in facts.deaths):
        raise refuse(RefusalCode.INVALID_TRANSITION, "death already recorded")
    return replace(facts, deaths=facts.deaths + (DeathFact(person_id, alleged),))
