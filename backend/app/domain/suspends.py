"""Scoped suspends: named conditions with machine-evaluable resume predicates.

Responsible for: the registry of suspend kinds, each with the action scope it
blocks, an `applies` predicate (the pause condition exists) and a `resumed`
predicate (the condition is satisfied). A suspend is open while applies and
not resumed, so a case resumes automatically when the facts change.
Must not: read the wall clock (today arrives in EvalContext), call a selector,
or treat consent as a condition. Notice and objection is the only scheme.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from .clocks import DateRange
from .notice import NoticeRecord, NoticeStatus, Objection, check_notice_service
from .periods import PeriodKey, PeriodSource, require_period
from .phases import Action, Phase, reached


class AliveClaim(StrEnum):
    """State of a claim that a person recorded as deceased is alive."""

    NONE = "none"
    OPEN = "open"
    RESOLVED = "resolved"


class Recording(StrEnum):
    """Whether one heir's interest has been recorded by the authority."""

    PENDING = "pending"
    RECORDED = "recorded"


@dataclass(frozen=True)
class DeathFact:
    """One recorded death. A case may hold several."""

    person_id: str
    alleged: DateRange | None
    in_heir_graph: bool = False
    alive_claim: AliveClaim = AliveClaim.NONE


@dataclass(frozen=True)
class CaseFacts:
    """Snapshot of what the file currently says. Built by the service layer."""

    deaths: tuple[DeathFact, ...] = ()
    governing_rules: tuple[tuple[str, str], ...] = ()
    heir_ids: tuple[str, ...] = ()
    notices: tuple[NoticeRecord, ...] = ()
    objections: tuple[Objection, ...] = ()
    parcel_lineage_open: bool = False
    office_return_reasons_open: tuple[str, ...] = ()
    order_recorded_on: date | None = None
    appeal_resolved: bool = False
    heir_recording: tuple[tuple[str, Recording], ...] = ()
    alienation_intended: bool = False
    has_minor_heir: bool = False
    court_permission_on_file: bool = False


@dataclass(frozen=True)
class EvalContext:
    """Injected evaluation inputs. Periods come from the rule pack and refuse when absent."""

    today: date
    phase: Phase
    jurisdiction: str
    periods: PeriodSource

    def period(self, key: PeriodKey) -> int:
        """Return the configured period for this jurisdiction, or refuse."""
        return require_period(self.periods, self.jurisdiction, key)


Predicate = Callable[[CaseFacts, EvalContext], bool]


class SuspendKind(StrEnum):
    """Every named pause condition."""

    AWAITING_DEATH_DATE = "awaiting_death_date"
    AWAITING_ROUTE = "awaiting_route"
    AWAITING_HEIR_GRAPH_FOR_DEATH = "awaiting_heir_graph_for_death"
    ALIVE_CLAIM_OPEN = "alive_claim_open"
    PARCEL_LINEAGE_OPEN = "parcel_lineage_open"
    AWAITING_NOTICE_SERVICE = "awaiting_notice_service"
    OBJECTION_WINDOW_OPEN = "objection_window_open"
    OBJECTION_UNDECIDED = "objection_undecided"
    OFFICE_RETURN_OPEN = "office_return_open"
    AWAITING_ORDER = "awaiting_order"
    APPEAL_PERIOD_RUNNING = "appeal_period_running"
    PARTIAL_RECORDING_INCOMPLETE = "partial_recording_incomplete"
    ALIENATION_COURT_PERMISSION = "alienation_court_permission"


@dataclass(frozen=True)
class SuspendSpec:
    """A suspend kind: what it blocks, when it applies, when it is satisfied."""

    kind: SuspendKind
    blocks: frozenset[Action]
    applies: Predicate
    resumed: Predicate


def _rule_ids(facts: CaseFacts) -> set[str]:
    return {pid for pid, _ in facts.governing_rules}


def _status(f: CaseFacts, c: EvalContext) -> NoticeStatus:
    window = c.period(PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS)
    return check_notice_service(f.heir_ids, f.notices, f.objections, c.today, window).status


def _notice_closed(f: CaseFacts, c: EvalContext) -> bool:
    return _status(f, c) is NoticeStatus.WINDOW_CLOSED


def _served(f: CaseFacts, c: EvalContext) -> bool:
    return _status(f, c) is not NoticeStatus.NOT_SERVED


def _notice_stage(f: CaseFacts, c: EvalContext) -> bool:
    return reached(c.phase, Phase.NOTICE) and bool(f.heir_ids)


def _appeal_deadline(f: CaseFacts, c: EvalContext) -> date | None:
    if f.order_recorded_on is None:
        return None
    return f.order_recorded_on + timedelta(days=c.period(PeriodKey.APPEAL_DAYS))


def _appeal_over(f: CaseFacts, c: EvalContext) -> bool:
    deadline = _appeal_deadline(f, c)
    return f.appeal_resolved or (deadline is not None and c.today > deadline)


_ALL = frozenset({Action.ADVANCE})
_PACK_AND_AFTER = frozenset({Action.BUILD_PACK, Action.SUBMIT, Action.COMPLETE})

SPECS: tuple[SuspendSpec, ...] = (
    SuspendSpec(
        SuspendKind.AWAITING_DEATH_DATE,
        _ALL | _PACK_AND_AFTER,
        lambda f, c: any(d.alleged is None for d in f.deaths),
        lambda f, c: all(d.alleged is not None for d in f.deaths),
    ),
    SuspendSpec(
        SuspendKind.AWAITING_ROUTE,
        _ALL | _PACK_AND_AFTER,
        lambda f, c: any(d.alleged is not None for d in f.deaths),
        lambda f, c: all(d.person_id in _rule_ids(f) for d in f.deaths if d.alleged is not None),
    ),
    SuspendSpec(
        SuspendKind.AWAITING_HEIR_GRAPH_FOR_DEATH,
        _ALL | _PACK_AND_AFTER,
        lambda f, c: any(not d.in_heir_graph for d in f.deaths) and reached(c.phase, Phase.HEIR_GRAPH),
        lambda f, c: all(d.in_heir_graph for d in f.deaths),
    ),
    SuspendSpec(
        SuspendKind.ALIVE_CLAIM_OPEN,
        _PACK_AND_AFTER,
        lambda f, c: any(d.alive_claim is not AliveClaim.NONE for d in f.deaths),
        lambda f, c: all(d.alive_claim is not AliveClaim.OPEN for d in f.deaths),
    ),
    SuspendSpec(
        SuspendKind.PARCEL_LINEAGE_OPEN,
        _PACK_AND_AFTER,
        lambda f, c: f.parcel_lineage_open,
        lambda f, c: not f.parcel_lineage_open,
    ),
    SuspendSpec(
        SuspendKind.AWAITING_NOTICE_SERVICE,
        frozenset({Action.BUILD_PACK, Action.SUBMIT, Action.COMPLETE}),
        _notice_stage,
        _served,
    ),
    SuspendSpec(
        SuspendKind.OBJECTION_WINDOW_OPEN,
        frozenset({Action.SUBMIT, Action.COMPLETE}),
        lambda f, c: _notice_stage(f, c) and _served(f, c),
        _notice_closed,
    ),
    # An objection never blocks other heirs' records or the submission: the authority decides it.
    SuspendSpec(
        SuspendKind.OBJECTION_UNDECIDED,
        frozenset({Action.COMPLETE}),
        lambda f, c: any(o.disposed_on is None for o in f.objections),
        lambda f, c: all(o.disposed_on is not None for o in f.objections),
    ),
    SuspendSpec(
        SuspendKind.OFFICE_RETURN_OPEN,
        frozenset({Action.SUBMIT, Action.COMPLETE}),
        lambda f, c: bool(f.office_return_reasons_open),
        lambda f, c: not f.office_return_reasons_open,
    ),
    SuspendSpec(
        SuspendKind.AWAITING_ORDER,
        frozenset({Action.COMPLETE}),
        lambda f, c: c.phase is Phase.SUBMITTED,
        lambda f, c: f.order_recorded_on is not None,
    ),
    SuspendSpec(
        SuspendKind.APPEAL_PERIOD_RUNNING,
        frozenset({Action.COMPLETE}),
        lambda f, c: f.order_recorded_on is not None,
        _appeal_over,
    ),
    SuspendSpec(
        SuspendKind.PARTIAL_RECORDING_INCOMPLETE,
        frozenset({Action.COMPLETE}),
        lambda f, c: reached(c.phase, Phase.ORDER_RECORDED) and bool(f.heir_recording),
        lambda f, c: all(s is Recording.RECORDED for _, s in f.heir_recording),
    ),
    # HMGA s.8: court permission attaches to alienation, never to recording a minor's interest.
    SuspendSpec(
        SuspendKind.ALIENATION_COURT_PERMISSION,
        frozenset({Action.ALIENATE}),
        lambda f, c: f.alienation_intended and f.has_minor_heir,
        lambda f, c: f.court_permission_on_file,
    ),
)
SPEC_BY_KIND: dict[SuspendKind, SuspendSpec] = {s.kind: s for s in SPECS}


def open_kinds(facts: CaseFacts, ctx: EvalContext) -> tuple[SuspendKind, ...]:
    """Kinds whose pause condition applies and is not yet satisfied."""
    return tuple(s.kind for s in SPECS if s.applies(facts, ctx) and not s.resumed(facts, ctx))
