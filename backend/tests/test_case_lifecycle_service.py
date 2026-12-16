"""Lifecycle service over an in-memory store: routing through the router, suspends, gate facts, refusals.

Time is injected; periods come from a stub PeriodSource except where the shipped (empty) periods.json is the point.
"""
import copy
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.application.case_lifecycle import CaseLifecycleService, FactsPatch
from app.application.case_routing import CaseRouteFacts
from app.domain.clocks import DateRange
from app.domain.periods import PeriodKey
from app.domain.refusals import RefusalCode, RefusalError
from app.domain.router import JurisdictionRouter
from app.domain.routing import LandClass, PersonalLaw, SixthSchedule, TribalStatus
from app.domain.service_errors import ServiceError, ServiceErrorKind
from app.infrastructure.rulepack_loader import load_pack, load_periods

LEGAL = Path(__file__).resolve().parents[2] / "data" / "legal"
PACK = load_pack(LEGAL)
ROUTER = JurisdictionRouter(PACK)
EMPTY_PERIODS = load_periods(LEGAL, PACK)
KA = CaseRouteFacts("Karnataka", LandClass.AGRICULTURAL, PersonalLaw.HINDU, TribalStatus.NOT_SCHEDULED_TRIBE,
                    SixthSchedule.NO)
NOTICE_WINDOW, APPEAL_WINDOW = 30, 60  # test fixtures only; the shipped pack holds no period
DEATH = DateRange.point(date(2010, 5, 1))
PRE_2005 = DateRange.point(date(1999, 5, 1))


class StubPeriods:
    """Test-only PeriodSource."""

    def get(self, jurisdiction: str, key: PeriodKey) -> int | None:
        return {PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS: NOTICE_WINDOW, PeriodKey.APPEAL_DAYS: APPEAL_WINDOW}[key]


class Clock:
    def __init__(self, day: date) -> None:
        self.day = day

    def now(self) -> datetime:
        return datetime(self.day.year, self.day.month, self.day.day, 12, 0, tzinfo=UTC)


class MemStore:
    def __init__(self, persons: set[str]) -> None:
        self.state: dict[str, Any] | None = None
        self.saves = 0
        self.persons = frozenset(persons)

    def load(self, case_id: uuid.UUID, *, for_update: bool) -> dict[str, Any] | None:
        return copy.deepcopy(self.state)

    def save(self, case_id: uuid.UUID, state: dict[str, Any]) -> None:
        self.state, self.saves = copy.deepcopy(state), self.saves + 1

    def list_cases(self, limit: int) -> list[tuple[uuid.UUID, dict[str, Any] | None]]:
        return [(CASE, copy.deepcopy(self.state))][:limit]

    def person_names(self, case_id: uuid.UUID) -> dict[str, str]:
        return {}

    def person_ids(self, case_id: uuid.UUID) -> frozenset[str]:
        return self.persons


CASE = uuid.uuid4()
DECEASED, H1, H2 = (str(uuid.uuid4()) for _ in range(3))
TODAY = date(2026, 3, 1)


def make(periods: Any = None, day: date = TODAY) -> tuple[CaseLifecycleService, MemStore, Clock]:
    store, clock = MemStore({DECEASED, H1, H2}), Clock(day)
    docs = PACK.settling_documents()
    return CaseLifecycleService(store, ROUTER, periods or StubPeriods(), clock, docs), store, clock


def to_heir_graph(svc: CaseLifecycleService) -> dict[str, Any]:
    svc.set_route_facts(CASE, KA)
    svc.add_death(CASE, DECEASED, DEATH)
    svc.patch_facts(CASE, FactsPatch(heir_ids=(H1, H2), in_heir_graph=(DECEASED,)))
    return svc.advance(CASE)


def codes(view: dict[str, Any]) -> set[str]:
    return {s["code"] for s in view["open_suspends"]}


def refusal_of(fn: Any, *a: Any, **k: Any) -> RefusalError:
    with pytest.raises(RefusalError) as e:
        fn(*a, **k)
    return e.value


# ---- routing through Stream C ----
def test_death_is_routed_through_the_router_and_never_by_default() -> None:
    svc, _, _ = make()
    v = svc.add_death(CASE, DECEASED, DEATH)
    assert "awaiting_route" in codes(v) and v["deaths"][0]["refusals"][0]["code"] == "STATE_UNKNOWN"
    v = svc.set_route_facts(CASE, KA)
    assert "awaiting_route" not in codes(v) and v["deaths"][0]["module_id"] == "ka.hsa_intestate.post_2005"


def test_correcting_the_date_reselects_and_drops_the_old_rule() -> None:
    svc, _, _ = make()
    svc.set_route_facts(CASE, KA)
    svc.add_death(CASE, DECEASED, DEATH)
    v = svc.correct_death_date(CASE, DECEASED, PRE_2005)
    assert v["deaths"][0]["module_id"] is None and "awaiting_route" in codes(v)
    assert v["deaths"][0]["refusals"][0]["code"] == RefusalCode.KARNATAKA_S6A_UNVERIFIED.value
    assert svc.gate_facts(CASE)["no_open_suspend_or_refusal"] is False


def test_death_without_a_date_suspends_with_a_reason() -> None:
    svc, _, _ = make()
    svc.set_route_facts(CASE, KA)
    v = svc.add_death(CASE, DECEASED, None)
    assert codes(v) == {"awaiting_death_date"} and v["open_suspends"][0]["reason"]
    assert "advance" in v["blocked_actions"]


# ---- empty periods.json: suspend cleanly, never invent a number ----
def test_shipped_periods_file_is_empty() -> None:
    assert EMPTY_PERIODS.entries == ()


def test_entering_notice_refuses_period_not_configured_and_changes_nothing() -> None:
    svc, store, _ = make(EMPTY_PERIODS)
    svc.set_route_facts(CASE, KA)
    svc.add_death(CASE, DECEASED, DEATH)
    svc.patch_facts(CASE, FactsPatch(heir_ids=(H1, H2), in_heir_graph=(DECEASED,)))
    view = svc.state(CASE)
    assert view["phase"] == "intake" and view["next_step"]["permitted"] is True
    svc.advance(CASE)
    before = store.saves
    view = svc.state(CASE)
    assert view["phase"] == "heir_graph" and view["held"] is None
    assert view["next_step"]["permitted"] is False
    assert view["next_step"]["refusal"]["code"] == "PERIOD_NOT_CONFIGURED" and view["next_step"]["refusal"]["reason"]
    err = refusal_of(svc.advance, CASE)
    assert err.code is RefusalCode.PERIOD_NOT_CONFIGURED and "Karnataka" in (err.refusal.detail or "")
    assert store.saves == before and svc.state(CASE)["phase"] == "heir_graph"


def test_a_case_already_in_notice_shows_a_hold_when_periods_vanish() -> None:
    svc, store, _ = make()
    to_heir_graph(svc)
    svc.advance(CASE)
    degraded = CaseLifecycleService(store, ROUTER, EMPTY_PERIODS, Clock(TODAY))
    v = degraded.state(CASE)
    assert v["phase"] == "notice" and v["held"]["code"] == "PERIOD_NOT_CONFIGURED" and v["held"]["reason"]
    gate = degraded.gate_facts(CASE)
    assert gate == {"no_open_suspend_or_refusal": None, "notice_served_no_objection": None}


# ---- full path with fixture periods ----
def test_notice_window_gate_and_objections_over_time() -> None:
    svc, _, clock = make()
    to_heir_graph(svc)
    v = svc.advance(CASE)
    assert v["phase"] == "notice" and "awaiting_notice_service" in codes(v)
    assert refusal_of(svc.advance, CASE).code is RefusalCode.CASE_SUSPENDED
    assert svc.gate_facts(CASE)["notice_served_no_objection"] is False
    svc.record_notice(CASE, H1, TODAY, "personal")
    v = svc.record_notice(CASE, H2, TODAY, "postal")
    assert codes(v) == {"objection_window_open"}
    v = svc.advance(CASE)
    assert v["phase"] == "packet_ready"
    assert refusal_of(svc.advance, CASE).code is RefusalCode.CASE_SUSPENDED
    assert svc.gate_facts(CASE)["notice_served_no_objection"] is False
    clock.day = TODAY + timedelta(days=NOTICE_WINDOW + 1)
    assert svc.gate_facts(CASE) == {"no_open_suspend_or_refusal": True, "notice_served_no_objection": True}
    assert svc.advance(CASE)["phase"] == "submitted"


def test_open_objection_blocks_the_gate_and_a_decision_lifts_it() -> None:
    svc, _, clock = make()
    to_heir_graph(svc)
    svc.advance(CASE)
    svc.record_notice(CASE, H1, TODAY, "personal")
    svc.record_notice(CASE, H2, TODAY, "personal")
    clock.day = TODAY + timedelta(days=NOTICE_WINDOW + 1)
    v = svc.record_objection(CASE, H2, clock.day)
    assert "objection_undecided" in codes(v)
    assert svc.gate_facts(CASE)["notice_served_no_objection"] is False
    v = svc.dispose_objection(CASE, H2, clock.day, clock.day)
    assert "objection_undecided" not in codes(v)
    assert svc.gate_facts(CASE)["notice_served_no_objection"] is True


def test_order_starts_the_appeal_clock_from_the_order_date() -> None:
    svc, _, clock = make()
    to_heir_graph(svc)
    svc.advance(CASE)
    svc.record_notice(CASE, H1, TODAY, "personal")
    svc.record_notice(CASE, H2, TODAY, "personal")
    clock.day = TODAY + timedelta(days=NOTICE_WINDOW + 1)
    svc.advance(CASE)
    svc.advance(CASE)
    assert refusal_of(svc.advance, CASE).code is RefusalCode.INVALID_TRANSITION  # no order yet
    v = svc.record_order(CASE, clock.day)
    assert "appeal_period_running" in codes(v)
    assert svc.advance(CASE)["phase"] == "order_recorded"
    assert refusal_of(svc.advance, CASE).code is RefusalCode.CASE_SUSPENDED
    clock.day += timedelta(days=APPEAL_WINDOW + 1)
    assert svc.advance(CASE)["phase"] == "completed"


# ---- gate facts are never vacuously true ----
def test_gate_facts_are_unknown_before_anything_is_recorded() -> None:
    svc, _, _ = make()
    assert svc.gate_facts(CASE) == {"no_open_suspend_or_refusal": None, "notice_served_no_objection": None}
    svc.set_route_facts(CASE, KA)
    assert svc.gate_facts(CASE)["no_open_suspend_or_refusal"] is None  # no death recorded


def test_gate_facts_with_empty_periods_never_claim_notice_is_clean() -> None:
    svc, _, _ = make(EMPTY_PERIODS)
    svc.set_route_facts(CASE, KA)
    svc.add_death(CASE, DECEASED, DEATH)
    svc.patch_facts(CASE, FactsPatch(heir_ids=(H1,)))
    svc.record_notice(CASE, H1, TODAY, "personal")
    assert svc.gate_facts(CASE)["notice_served_no_objection"] is None


# ---- refusals and errors ----
def test_terminal_case_refuses_further_change() -> None:
    svc, _, _ = make()
    v = svc.withdraw(CASE, "family chose to stop")
    assert v["terminal"] is True and v["next_step"] is None
    assert refusal_of(svc.add_death, CASE, DECEASED, DEATH).code is RefusalCode.CASE_TERMINAL
    assert refusal_of(svc.advance, CASE).code is RefusalCode.CASE_TERMINAL
    assert svc.gate_facts(CASE)["no_open_suspend_or_refusal"] is None


def test_unknown_person_future_date_and_bad_mode_are_stable_errors() -> None:
    svc, store, _ = make()
    with pytest.raises(ServiceError) as e:
        svc.add_death(CASE, str(uuid.uuid4()), DEATH)
    assert e.value.code == "PERSON_NOT_IN_CASE" and e.value.kind is ServiceErrorKind.INVALID
    with pytest.raises(ServiceError) as e:
        svc.add_death(CASE, DECEASED, DateRange.point(TODAY + timedelta(days=1)))
    assert e.value.code == "DATE_IN_FUTURE"
    svc.patch_facts(CASE, FactsPatch(heir_ids=(H1,)))
    bad = refusal_of(svc.record_notice, CASE, H1, TODAY, "carrier-pigeon")
    assert bad.code is RefusalCode.UNRECOGNISED_SERVICE_MODE
    with pytest.raises(ServiceError) as e:
        svc.record_notice(CASE, H2, TODAY, "personal")  # not a listed successor
    assert e.value.code == "PERSON_NOT_IN_CASE"
    with pytest.raises(ServiceError) as e:
        svc.dispose_objection(CASE, H1, TODAY, TODAY)
    assert e.value.code == "UNKNOWN_OBJECTION"
    assert store.saves == 1  # only the heir list was saved


def test_unreadable_stored_state_is_internal() -> None:
    svc, store, _ = make()
    store.state = {"v": 1, "route": None}
    with pytest.raises(ServiceError) as e:
        svc.state(CASE)
    assert e.value.kind is ServiceErrorKind.INTERNAL


def test_state_round_trips_through_json() -> None:
    svc, store, _ = make()
    to_heir_graph(svc)
    first = svc.state(CASE)
    other = CaseLifecycleService(store, ROUTER, StubPeriods(), Clock(TODAY))
    assert other.state(CASE) == first


# ---- refusals carry their basis and settling document ----
def test_refusals_carry_rests_on_and_resolving_document_everywhere() -> None:
    svc, _, _ = make(EMPTY_PERIODS)
    svc.set_route_facts(CASE, KA)
    svc.add_death(CASE, DECEASED, DEATH)
    svc.patch_facts(CASE, FactsPatch(heir_ids=(H1,), in_heir_graph=(DECEASED,)))
    svc.advance(CASE)
    err = refusal_of(svc.advance, CASE)
    assert err.refusal.rests_on and err.refusal.resolving_document
    ns = svc.state(CASE)["next_step"]["refusal"]
    assert ns["code"] == "PERIOD_NOT_CONFIGURED" and ns["rests_on"] and ns["resolving_document"]
    svc.correct_death_date(CASE, DECEASED, PRE_2005)  # router refusal keeps its ledger document
    r = svc.state(CASE)["deaths"][0]["refusals"][0]
    assert r["code"] == "KARNATAKA_S6A_UNVERIFIED" and r["rests_on"] and r["resolving_document"]


def test_case_list_rows() -> None:
    svc, store, _ = make()
    assert svc.list_cases(10)[0] == {"id": str(CASE), "jurisdiction": None, "lifecycle_state": None,
                                     "started": False, "anything_open": False, "open_suspend_count": 0}
    svc.set_route_facts(CASE, KA)
    svc.add_death(CASE, DECEASED, None)
    row = svc.list_cases(10)[0]
    assert row["jurisdiction"] == "Karnataka" and row["lifecycle_state"] == "intake"
    assert row["anything_open"] is True and row["open_suspend_count"] == 1
    store.state = {"v": 9}
    assert svc.list_cases(10)[0]["unreadable"] is True


def test_a_scheduled_tribe_death_ends_the_case_as_refused() -> None:
    svc, _, _ = make()
    svc.set_route_facts(CASE, CaseRouteFacts("Karnataka", LandClass.AGRICULTURAL, PersonalLaw.HINDU,
                                             TribalStatus.SCHEDULED_TRIBE, SixthSchedule.NO))
    view = svc.add_death(CASE, DECEASED, DEATH)
    assert (view["phase"], view["terminal"]) == ("refused", True)
    assert view["terminal_reason"] == RefusalCode.SCHEDULED_TRIBE_EXCLUDED.value
    assert view["open_suspends"] == []
    assert view["deaths"][0]["refusals"][0]["code"] == RefusalCode.SCHEDULED_TRIBE_EXCLUDED.value
