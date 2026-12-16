"""Case lifecycle service: drives Stream D's core for one case, resolving rules through Stream C's router.

Responsible for: loading and saving a case's lifecycle state, applying one fact or action at a time,
reconciling every suspend, reading periods only through the PeriodSource port, and deriving the two gate facts
the lifecycle owns. Time is injected.
Must not: open a database session, hold a statutory number, choose a rule itself, or save anything when a
step is refused (nothing is stored unless the whole step succeeds).
"""
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta, timezone
from functools import wraps
from typing import Any, TypeVar
from uuid import UUID

from app.application import lifecycle_codec as codec
from app.application.case_routing import CaseRouteFacts, RouterRuleSelector
from app.application.lifecycle_codec import Stored
from app.application.lifecycle_view import refusal_json, suspends_json
from app.application.ports import JurisdictionRouter, LifecycleStore
from app.domain import lifecycle as core
from app.domain.clock import Clock
from app.domain.clocks import DateRange
from app.domain.notice import NoticeRecord, NoticeStatus, Objection, check_notice_service, parse_service_mode
from app.domain.periods import PeriodKey, PeriodSource
from app.domain.phases import FORWARD, TERMINAL, Phase, reached
from app.domain.refusals import RefusalCode, RefusalError, build_refusal, refuse
from app.domain.routing import Refused, Resolved
from app.domain.service_errors import (
    DATE_IN_FUTURE,
    PERSON_NOT_IN_CASE,
    UNKNOWN_OBJECTION,
    ServiceError,
    invalid,
)
from app.domain.suspends import SPEC_BY_KIND, AliveClaim, CaseFacts, DeathFact, EvalContext, Recording

_T = TypeVar("_T")
IST = timezone(timedelta(hours=5, minutes=30), "IST")
PERIOD_CODES = frozenset({RefusalCode.PERIOD_NOT_CONFIGURED, RefusalCode.PERIOD_INVALID})
UNSPECIFIED_JURISDICTION = "unspecified"


class _NoRouteFacts:
    """Selector used before route facts are recorded: the state is unknown, so the router would refuse."""

    def select(self, alleged: DateRange | None) -> Resolved | Refused:
        """Always refuse with STATE_UNKNOWN."""
        return Refused((build_refusal(RefusalCode.STATE_UNKNOWN),))


@dataclass(frozen=True)
class FactsPatch:
    """Optional replacements for plain facts; None leaves a fact alone."""

    heir_ids: tuple[str, ...] | None = None
    in_heir_graph: tuple[str, ...] | None = None
    alive_claims: tuple[tuple[str, AliveClaim], ...] | None = None
    parcel_lineage_open: bool | None = None
    office_return_reasons_open: tuple[str, ...] | None = None
    heir_recording: tuple[tuple[str, Recording], ...] | None = None
    alienation_intended: bool | None = None
    has_minor_heir: bool | None = None
    court_permission_on_file: bool | None = None


def _enriched(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Re-raise any refusal with the ledger's settling documents, which a bare domain refusal cannot know."""
    @wraps(fn)
    def wrapper(self: "CaseLifecycleService", *a: Any, **k: Any) -> Any:
        try:
            return fn(self, *a, **k)
        except RefusalError as e:
            r = e.refusal
            raise RefusalError(build_refusal(r.code, self._docs, r.detail)) from e
    return wrapper


class CaseLifecycleService:
    """One instance per request; all state lives behind the store port."""

    def __init__(
        self, store: LifecycleStore, router: JurisdictionRouter, periods: PeriodSource, clock: Clock,
        settling_documents: dict[str, str] | None = None,
    ) -> None:
        self._docs = settling_documents or {}
        self._store = store
        self._router = router
        self._periods = periods
        self._clock = clock

    # ---- helpers ----
    def _today(self) -> date:
        return self._clock.now().astimezone(IST).date()

    def _ctx(self, st: Stored, phase: Phase | None = None) -> EvalContext:
        state = st.route.state if st.route else UNSPECIFIED_JURISDICTION
        return EvalContext(self._today(), phase or st.case.phase, state, self._periods)

    def _selector(self, route: CaseRouteFacts | None) -> core.RuleSelector:
        return RouterRuleSelector(self._router, route) if route else _NoRouteFacts()

    def _load(self, case_id: UUID, *, lock: bool) -> Stored:
        raw = self._store.load(case_id, for_update=lock)
        return codec.fresh() if raw is None else codec.decode(raw)

    def _persons(self, case_id: UUID, ids: tuple[str, ...]) -> None:
        known = self._store.person_ids(case_id)
        if any(i not in known for i in ids):
            raise invalid(PERSON_NOT_IN_CASE, "A person named in the request is not on this case.")

    def _not_future(self, *days: date | None) -> None:
        if any(d is not None and d > self._today() for d in days):
            raise invalid(DATE_IN_FUTURE, "A date in the request is later than today.")

    @staticmethod
    def _live(st: Stored) -> None:
        if st.case.phase in TERMINAL:
            raise refuse(RefusalCode.CASE_TERMINAL, f"case is {st.case.phase.value}; open a new case")

    def _select_all(self, st: Stored) -> CaseFacts:
        """Re-run rule selection for every dated death; an old rule is never kept."""
        selector = self._selector(st.route)
        rules: list[tuple[str, str]] = []
        for d in st.facts.deaths:
            if d.alleged is None:
                continue
            outcome = selector.select(d.alleged)
            if isinstance(outcome, Resolved):
                rules.append((d.person_id, outcome.module_id))
        return replace(st.facts, governing_rules=tuple(rules))

    def _settle(self, st: Stored) -> Stored:
        return replace(st, case=core.reconcile(st.case, st.facts, self._ctx(st)))

    def _exclude(self, st: Stored) -> Stored:
        """End the case when the law itself excludes it; no later fact could lift such a refusal."""
        selector = self._selector(st.route)
        for d in st.facts.deaths:
            outcome = None if d.alleged is None else selector.select(d.alleged)
            if isinstance(outcome, Refused):
                for r in outcome.refusals:
                    if r.code in core.PERMANENT_REFUSAL_CODES:
                        return replace(st, case=core.refuse_permanently(st.case, r.code, self._today()))
        return st

    def _mutate(self, case_id: UUID, step: Any) -> dict[str, Any]:
        st = self._load(case_id, lock=True)
        new: Stored = step(st)
        self._store.save(case_id, codec.encode(new))
        return self._view(case_id, new)

    # ---- reads ----
    def list_cases(self, limit: int) -> list[dict[str, Any]]:
        """One row per case: id, jurisdiction, lifecycle state, and whether anything is open."""
        out: list[dict[str, Any]] = []
        for case_id, raw in self._store.list_cases(limit):
            row: dict[str, Any] = {"id": str(case_id), "jurisdiction": None, "lifecycle_state": None,
                                   "started": raw is not None, "anything_open": False, "open_suspend_count": 0}
            if raw is not None:
                try:
                    v = self._view(case_id, codec.decode(raw))
                except ServiceError:
                    row.update(anything_open=None, open_suspend_count=None, unreadable=True)
                else:
                    held = v["held"] is not None
                    row.update(jurisdiction=(v["route"] or {}).get("state"), lifecycle_state=v["phase"],
                               open_suspend_count=len(v["open_suspends"]),
                               anything_open=held or bool(v["open_suspends"]))
            out.append(row)
        return out

    @_enriched
    def state(self, case_id: UUID) -> dict[str, Any]:
        """Current lifecycle view; a missing period shows as a hold with its reason, never as an error."""
        return self._view(case_id, self._load(case_id, lock=False))

    def _rj(self, r: Any) -> dict[str, Any]:
        return refusal_json(build_refusal(r.code, self._docs, r.detail))

    def _view(self, case_id: UUID, st: Stored) -> dict[str, Any]:
        ctx = self._ctx(st)
        held: dict[str, Any] | None = None
        live = st.case
        try:
            live = core.reconcile(st.case, st.facts, ctx)
        except RefusalError as e:
            if e.code not in PERIOD_CODES:
                raise
            held = self._rj(e.refusal)
        next_step: dict[str, Any] | None = None
        target = FORWARD.get(live.phase)
        if target is not None and live.phase not in TERMINAL:
            next_step = {"to": target.value, "permitted": False, "refusal": held}
            if held is None:
                try:
                    core.advance(live, st.facts, ctx)
                    next_step["permitted"] = True
                except RefusalError as e:
                    next_step["refusal"] = self._rj(e.refusal)
        return {
            "case_id": str(case_id),
            "phase": live.phase.value,
            "terminal": live.phase in TERMINAL,
            "terminal_reason": live.terminal_reason,
            "held": held,
            "open_suspends": suspends_json(live),
            "next_step": next_step,
            "blocked_actions": sorted({a.value for k in live.open_suspends for a in SPEC_BY_KIND[k].blocks}),
            "pack_stale": live.pack_stale,
            "route": None if st.route is None else {
                "state": st.route.state, "land_class": st.route.land_class.value,
                "personal_law": st.route.personal_law.value, "tribal_status": st.route.tribal_status.value,
                "sixth_schedule": st.route.sixth_schedule.value,
            },
            "deaths": self._deaths_json(case_id, st),
            "history": [{"on": h.on.isoformat(), "kind": h.kind, "detail": h.detail} for h in live.history],
        }

    def _deaths_json(self, case_id: UUID, st: Stored) -> list[dict[str, Any]]:
        names = self._store.person_names(case_id) if st.facts.deaths else {}
        return [self._death_json(st, d, names.get(d.person_id)) for d in st.facts.deaths]

    def _death_json(self, st: Stored, d: DeathFact, name: str | None) -> dict[str, Any]:
        alleged = None if d.alleged is None else {
            "earliest": d.alleged.earliest.isoformat(), "latest": d.alleged.latest.isoformat()}
        out: dict[str, Any] = {"person_id": d.person_id, "name": name, "alleged": alleged,
                               "module_id": None, "refusals": []}
        if d.alleged is None:
            return out
        outcome = self._selector(st.route).select(d.alleged)
        if isinstance(outcome, Resolved):
            out["module_id"] = outcome.module_id
        else:
            out["refusals"] = [refusal_json(r) for r in outcome.refusals]
        return out

    def gate_facts(self, case_id: UUID) -> dict[str, bool | None]:
        """The two gate facts the lifecycle owns; None means not yet assessable, which the gate treats as unmet."""
        out: dict[str, bool | None] = {"no_open_suspend_or_refusal": None, "notice_served_no_objection": None}
        raw = self._store.load(case_id, for_update=False)
        if raw is None:
            return out
        st = codec.decode(raw)
        ctx = self._ctx(st)
        out["no_open_suspend_or_refusal"] = self._no_open_suspend(st, ctx)
        out["notice_served_no_objection"] = self._notice_clean(st, ctx)
        return out

    @staticmethod
    def _no_open_suspend(st: Stored, ctx: EvalContext) -> bool | None:
        if not st.facts.deaths:
            return None
        if st.case.phase in TERMINAL and st.case.phase is not Phase.COMPLETED:
            return False
        try:
            live = core.reconcile(st.case, st.facts, ctx)
        except RefusalError as e:
            return None if e.code in PERIOD_CODES else False
        ruled = {p for p, _ in st.facts.governing_rules}
        return not live.open_suspends and all(d.person_id in ruled for d in st.facts.deaths)

    @staticmethod
    def _notice_clean(st: Stored, ctx: EvalContext) -> bool | None:
        f = st.facts
        if not f.heir_ids or any(o.disposed_on is None for o in f.objections):
            return False
        try:
            report = check_notice_service(
                f.heir_ids, f.notices, f.objections, ctx.today, ctx.period(PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS)
            )
        except RefusalError as e:
            return None if e.code in PERIOD_CODES else False
        return report.status is NoticeStatus.WINDOW_CLOSED

    # ---- writes ----
    @_enriched
    def set_route_facts(self, case_id: UUID, route: CaseRouteFacts) -> dict[str, Any]:
        """Record the facts that do not depend on the death date, then re-select every rule."""
        def step(st: Stored) -> Stored:
            self._live(st)
            moved = replace(st, route=route)
            return self._exclude(self._settle(replace(moved, facts=self._select_all(moved))))
        return self._mutate(case_id, step)

    @_enriched
    def add_death(self, case_id: UUID, person_id: str, alleged: DateRange | None) -> dict[str, Any]:
        """Record a death; its rule is selected at once, and a missing date or refusal leaves a suspend."""
        self._persons(case_id, (person_id,))
        self._not_future(None if alleged is None else alleged.latest)

        def step(st: Stored) -> Stored:
            self._live(st)
            moved = replace(st, facts=core.add_death(st.facts, person_id, alleged))
            return self._exclude(self._settle(replace(moved, facts=self._select_all(moved))))
        return self._mutate(case_id, step)

    @_enriched
    def correct_death_date(self, case_id: UUID, person_id: str, alleged: DateRange | None) -> dict[str, Any]:
        """Replace a death's date; rule selection re-runs and the old rule is dropped."""
        self._not_future(None if alleged is None else alleged.latest)

        def step(st: Stored) -> Stored:
            res = core.correct_death_date(
                st.case, st.facts, person_id, alleged, self._selector(st.route), self._ctx(st)
            )
            return replace(st, case=res.case, facts=res.facts)
        return self._mutate(case_id, step)

    @_enriched
    def patch_facts(self, case_id: UUID, patch: FactsPatch) -> dict[str, Any]:
        """Replace plain facts. People named must be on the case; recordings must be for listed successors."""
        self._persons(case_id, patch.heir_ids or ())

        def step(st: Stored) -> Stored:
            self._live(st)
            f = st.facts
            heirs = f.heir_ids if patch.heir_ids is None else patch.heir_ids
            known_deaths = {d.person_id for d in f.deaths}
            graph = None if patch.in_heir_graph is None else set(patch.in_heir_graph)
            claims = None if patch.alive_claims is None else dict(patch.alive_claims)
            if (graph and not graph <= known_deaths) or (claims and not set(claims) <= known_deaths):
                raise invalid(PERSON_NOT_IN_CASE, "A death named in the request has not been recorded.")
            if patch.heir_recording and any(h not in heirs for h, _ in patch.heir_recording):
                raise invalid(PERSON_NOT_IN_CASE, "A recording names someone who is not a listed successor.")
            deaths = tuple(
                replace(
                    d,
                    in_heir_graph=d.in_heir_graph if graph is None else d.person_id in graph,
                    alive_claim=d.alive_claim if claims is None else claims.get(d.person_id, AliveClaim.NONE),
                )
                for d in f.deaths
            )
            new = replace(
                f, deaths=deaths, heir_ids=heirs,
                parcel_lineage_open=_pick(patch.parcel_lineage_open, f.parcel_lineage_open),
                office_return_reasons_open=_pick(patch.office_return_reasons_open, f.office_return_reasons_open),
                heir_recording=_pick(patch.heir_recording, f.heir_recording),
                alienation_intended=_pick(patch.alienation_intended, f.alienation_intended),
                has_minor_heir=_pick(patch.has_minor_heir, f.has_minor_heir),
                court_permission_on_file=_pick(patch.court_permission_on_file, f.court_permission_on_file),
            )
            return self._settle(replace(st, facts=new))
        return self._mutate(case_id, step)

    @_enriched
    def record_notice(self, case_id: UUID, heir_id: str, served_on: date, mode: str) -> dict[str, Any]:
        """Record service of notice on one listed successor."""
        self._not_future(served_on)
        parsed = parse_service_mode(mode)

        def step(st: Stored) -> Stored:
            self._live(st)
            self._listed(st, heir_id)
            notices = st.facts.notices + (NoticeRecord(heir_id, served_on, parsed),)
            return self._settle(replace(st, facts=replace(st.facts, notices=notices)))
        return self._mutate(case_id, step)

    @_enriched
    def record_objection(self, case_id: UUID, heir_id: str, filed_on: date) -> dict[str, Any]:
        """Record an objection; it goes to the authority and never halts other records."""
        self._not_future(filed_on)

        def step(st: Stored) -> Stored:
            self._live(st)
            self._listed(st, heir_id)
            objections = st.facts.objections + (Objection(heir_id, filed_on),)
            return self._settle(replace(st, facts=replace(st.facts, objections=objections)))
        return self._mutate(case_id, step)

    @_enriched
    def dispose_objection(self, case_id: UUID, heir_id: str, filed_on: date, disposed_on: date) -> dict[str, Any]:
        """Record the authority's decision on the earliest matching open objection."""
        self._not_future(disposed_on)

        def step(st: Stored) -> Stored:
            self._live(st)
            objs = list(st.facts.objections)
            for i, o in enumerate(objs):
                if o.heir_id == heir_id and o.filed_on == filed_on and o.disposed_on is None:
                    if disposed_on < filed_on:
                        raise invalid(DATE_IN_FUTURE, "A decision cannot come before the objection was filed.")
                    objs[i] = replace(o, disposed_on=disposed_on)
                    return self._settle(replace(st, facts=replace(st.facts, objections=tuple(objs))))
            raise invalid(UNKNOWN_OBJECTION, "No open objection matches that person and date.")
        return self._mutate(case_id, step)

    @_enriched
    def record_order(self, case_id: UUID, on: date) -> dict[str, Any]:
        """Record the authority's order; the appeal clock runs from this date, not from the death."""
        self._not_future(on)

        def step(st: Stored) -> Stored:
            self._live(st)
            if not reached(st.case.phase, Phase.SUBMITTED):
                raise refuse(RefusalCode.INVALID_TRANSITION, "no order can be recorded before submission")
            return self._settle(replace(st, facts=replace(st.facts, order_recorded_on=on)))
        return self._mutate(case_id, step)

    @_enriched
    def resolve_appeal(self, case_id: UUID) -> dict[str, Any]:
        """Mark any appeal as finally resolved."""
        def step(st: Stored) -> Stored:
            self._live(st)
            if st.facts.order_recorded_on is None:
                raise refuse(RefusalCode.INVALID_TRANSITION, "no order recorded, so there is no appeal to resolve")
            return self._settle(replace(st, facts=replace(st.facts, appeal_resolved=True)))
        return self._mutate(case_id, step)

    @_enriched
    def advance(self, case_id: UUID) -> dict[str, Any]:
        """Move to the next phase, or refuse naming every blocking suspend or the missing period."""
        def step(st: Stored) -> Stored:
            return replace(st, case=core.advance(st.case, st.facts, self._ctx(st)))
        return self._mutate(case_id, step)

    @_enriched
    def withdraw(self, case_id: UUID, reason: str) -> dict[str, Any]:
        """Claimant withdraws; terminal."""
        return self._mutate(case_id, lambda st: replace(st, case=core.withdraw(st.case, reason, self._today())))

    @_enriched
    def refer(self, case_id: UUID, target: str) -> dict[str, Any]:
        """Hand to legal aid or a court; terminal."""
        return self._mutate(case_id, lambda st: replace(st, case=core.refer(st.case, target, self._today())))

    @staticmethod
    def _listed(st: Stored, heir_id: str) -> None:
        if heir_id not in st.facts.heir_ids:
            raise invalid(PERSON_NOT_IN_CASE, "That person is not a listed successor on this case.")


def _pick(new: _T | None, old: _T) -> _T:
    return old if new is None else new

