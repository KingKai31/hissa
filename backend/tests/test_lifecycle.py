"""Lifecycle tests: representability, notice-and-objection, minor scope, clocks, NOC refusal."""

from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.application.case_routing import CaseRouteFacts, RouterRuleSelector
from app.domain.clocks import DateRange, clock_end, clock_start, rule_selection_date
from app.domain.events import EventDates
from app.domain.lifecycle import (
    Case,
    add_death,
    advance,
    blocked_by,
    can,
    correct_death_date,
    reconcile,
    refer,
    refuse_permanently,
    withdraw,
)
from app.domain.noc import NocEvidence, SingleNameBasis, authorise_single_name_packet
from app.domain.notice import (
    NoticeRecord,
    NoticeStatus,
    Objection,
    ServiceMode,
    check_notice_service,
    parse_service_mode,
)
from app.domain.periods import PeriodKey, require_period
from app.domain.phases import TERMINAL, Action, Phase
from app.domain.refusals import RefusalCode as R
from app.domain.refusals import RefusalError as Refusal
from app.domain.router import JurisdictionRouter
from app.domain.routing import LandClass, PersonalLaw, SixthSchedule, TribalStatus
from app.domain.suspends import (
    SPECS,
    AliveClaim,
    CaseFacts,
    DeathFact,
    EvalContext,
    Recording,
    SuspendKind,
)
from app.infrastructure.rulepack_loader import load_pack

BOUNDARY = date(2005, 9, 9)
T0 = date(2026, 1, 1)
WINDOW = 30
APPEAL = 60


LEGAL = Path(__file__).resolve().parents[2] / "data" / "legal"
KA_POST = "ka.hsa_intestate.post_2005"
KA_FACTS = CaseRouteFacts(
    "Karnataka", LandClass.AGRICULTURAL, PersonalLaw.HINDU, TribalStatus.NOT_SCHEDULED_TRIBE, SixthSchedule.NO
)
SELECTOR = RouterRuleSelector(JurisdictionRouter(load_pack(LEGAL)), KA_FACTS)


class DictPeriods:
    """Test double for the rule-pack loader."""

    def __init__(self, values: dict[tuple[str, PeriodKey], int | None]) -> None:
        self.values = values

    def get(self, jurisdiction: str, key: PeriodKey) -> int | None:
        return self.values.get((jurisdiction, key))


J = "KA"
PERIODS = DictPeriods({(J, PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS): WINDOW, (J, PeriodKey.APPEAL_DAYS): APPEAL})


def ctx(today: date = T0, phase: Phase = Phase.INTAKE) -> EvalContext:
    return EvalContext(today, phase, J, PERIODS)


def served(heirs: tuple[str, ...], on: date) -> tuple[NoticeRecord, ...]:
    return tuple(NoticeRecord(h, on, ServiceMode.PERSONAL) for h in heirs)


def clean_facts(**kw: object) -> CaseFacts:
    base = CaseFacts(
        deaths=(DeathFact("p1", DateRange.point(date(2010, 5, 1)), in_heir_graph=True),),
        governing_rules=(("p1", KA_POST),),
        heir_ids=("h1", "h2"),
        notices=served(("h1", "h2"), T0),
    )
    return replace(base, **kw)  # type: ignore[arg-type]


def at(case: Case, facts: CaseFacts, today: date, phase: Phase | None = None) -> Case:
    return reconcile(replace(case, phase=phase or case.phase), facts, ctx(today))


def drive_to(phase: Phase, facts: CaseFacts, today: date) -> Case:
    case = Case()
    while case.phase is not phase:
        case = advance(case, facts, ctx(today, case.phase))
    return case


# ---- terminal exits ----


def test_four_terminal_exits_only() -> None:
    assert TERMINAL == {Phase.COMPLETED, Phase.WITHDRAWN, Phase.REFUSED, Phase.REFERRED}


def test_terminal_cannot_be_left() -> None:
    c = withdraw(Case(), "changed mind", T0)
    with pytest.raises(Refusal) as e:
        advance(c, clean_facts(), ctx())
    assert e.value.code is R.CASE_TERMINAL
    with pytest.raises(Refusal):
        refer(c, "DLSA", T0)


def test_refusal_terminal_only_for_permanent_codes() -> None:
    assert refuse_permanently(Case(), R.SCHEDULED_TRIBE_EXCLUDED, T0).phase is Phase.REFUSED
    with pytest.raises(Refusal) as e:
        refuse_permanently(Case(), R.ALLEGED_DATE_MISSING, T0)
    assert e.value.code is R.NOT_A_PERMANENT_REFUSAL


def test_exit_needs_reason() -> None:
    with pytest.raises(Refusal):
        withdraw(Case(), "  ", T0)


def test_every_suspend_has_a_resume_predicate_and_nonempty_scope() -> None:
    assert {s.kind for s in SPECS} == set(SuspendKind)
    assert all(s.blocks for s in SPECS)


# ---- representability: one test per routine situation ----


def test_second_death_mid_process_reopens_and_resumes() -> None:
    facts = clean_facts()
    case = drive_to(Phase.PACKET_READY, facts, T0 + timedelta(days=40))
    assert not case.pack_stale
    f2 = add_death(facts, "p2", DateRange.point(date(2026, 3, 1)))
    today = T0 + timedelta(days=41)
    c2 = at(case, f2, today)
    assert SuspendKind.AWAITING_HEIR_GRAPH_FOR_DEATH in c2.open_suspends
    assert SuspendKind.AWAITING_ROUTE in c2.open_suspends
    assert c2.pack_stale and c2.phase is Phase.PACKET_READY
    with pytest.raises(Refusal) as e:
        advance(c2, f2, ctx(today, c2.phase))
    assert e.value.code is R.CASE_SUSPENDED
    f3 = replace(
        f2,
        deaths=f2.deaths[:1] + (replace(f2.deaths[1], in_heir_graph=True),),
        governing_rules=f2.governing_rules + (("p2", KA_POST),),
    )
    c3 = at(c2, f3, today)
    assert c3.open_suspends == ()
    assert [h.kind for h in c3.history].count("suspend_resumed") == 2
    assert c3.phase is Phase.PACKET_READY  # nothing lost


def test_corrected_death_date_across_boundary_reruns_route_selection_end_to_end() -> None:
    sel = SELECTOR
    start = sel.select(DateRange.point(date(2010, 5, 1)))
    assert start.module_id == KA_POST  # type: ignore[union-attr]
    facts = clean_facts()
    case = drive_to(Phase.PACKET_READY, facts, T0 + timedelta(days=40))
    day = T0 + timedelta(days=41)
    # moved before 9 Sep 2005: the real router no longer yields the post-2005 module
    res = correct_death_date(case, facts, "p1", DateRange.point(date(2004, 1, 1)), sel, ctx(day, case.phase))
    assert res.previous_rule == KA_POST and res.new_rule is None
    assert "p1" not in dict(res.facts.governing_rules)
    assert SuspendKind.AWAITING_ROUTE in res.case.open_suspends and res.case.pack_stale
    assert any(
        h.kind == "death_date_corrected" and "refused(KARNATAKA_S6A_UNVERIFIED)" in h.detail for h in res.case.history
    )
    # moved back after 9 Sep 2005: route selection runs again and the rule returns, the suspend resumes
    back = correct_death_date(
        res.case, res.facts, "p1", DateRange.point(date(2010, 5, 1)), sel, ctx(day, res.case.phase)
    )
    assert back.new_rule == KA_POST and back.case.open_suspends == ()


def test_corrected_date_spanning_boundary_refuses_and_suspends_without_guessing() -> None:
    sel = SELECTOR
    facts = clean_facts()
    case = drive_to(Phase.PACKET_READY, facts, T0 + timedelta(days=40))
    span = DateRange(date(2005, 8, 1), date(2005, 10, 1))
    out = sel.select(span)
    assert out.primary.code is R.DATE_RANGE_SPANS_BOUNDARY  # type: ignore[union-attr]
    res = correct_death_date(case, facts, "p1", span, sel, ctx(T0 + timedelta(days=41), case.phase))
    assert res.new_rule is None and "p1" not in dict(res.facts.governing_rules)
    assert SuspendKind.AWAITING_ROUTE in res.case.open_suspends
    assert res.case.pack_stale


def test_missing_death_date_reaches_the_router_as_missing() -> None:
    assert SELECTOR.select(None).primary.code is R.ALLEGED_DATE_MISSING  # type: ignore[union-attr]


def test_null_death_date_suspends_awaiting_date() -> None:
    facts = clean_facts(deaths=(DeathFact("p1", None, in_heir_graph=True),), governing_rules=())
    c = at(Case(), facts, T0)
    assert SuspendKind.AWAITING_DEATH_DATE in c.open_suspends
    assert not can(c, facts, ctx(), Action.ADVANCE)


def test_partial_mutation_holds_without_asserting_completion() -> None:
    order = T0 + timedelta(days=10)
    facts = clean_facts(
        order_recorded_on=order,
        heir_recording=(("h1", Recording.RECORDED), ("h2", Recording.PENDING)),
    )
    after_appeal = order + timedelta(days=APPEAL + 1)
    case = at(Case(), facts, after_appeal, Phase.ORDER_RECORDED)
    assert case.open_suspends == (SuspendKind.PARTIAL_RECORDING_INCOMPLETE,)
    with pytest.raises(Refusal):
        advance(case, facts, ctx(after_appeal, case.phase))
    done = replace(facts, heir_recording=(("h1", Recording.RECORDED), ("h2", Recording.RECORDED)))
    final = advance(case, done, ctx(after_appeal, case.phase))
    assert final.phase is Phase.COMPLETED


def test_office_rejection_then_return_of_file() -> None:
    facts = clean_facts()
    case = drive_to(Phase.PACKET_READY, facts, T0 + timedelta(days=40))
    day = T0 + timedelta(days=41)
    rejected = replace(facts, office_return_reasons_open=("name mismatch",))
    c = at(case, rejected, day)
    assert SuspendKind.OFFICE_RETURN_OPEN in c.open_suspends
    assert blocked_by(c, Action.SUBMIT) and not blocked_by(c, Action.BUILD_PACK)
    cleared = replace(facts, office_return_reasons_open=())
    assert advance(c, cleared, ctx(day, c.phase)).phase is Phase.SUBMITTED


def test_office_rejection_after_submission_returns_file_and_allows_resubmission_record() -> None:
    facts = clean_facts()
    case = drive_to(Phase.SUBMITTED, facts, T0 + timedelta(days=40))
    day = T0 + timedelta(days=42)
    c = at(case, replace(facts, office_return_reasons_open=("x",)), day)
    assert SuspendKind.OFFICE_RETURN_OPEN in c.open_suspends and c.phase is Phase.SUBMITTED
    assert at(c, facts, day).open_suspends == (SuspendKind.AWAITING_ORDER,)


def test_parcel_split_or_resurvey_mid_case() -> None:
    facts = clean_facts(parcel_lineage_open=True)
    c = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=40))
    assert SuspendKind.PARCEL_LINEAGE_OPEN in c.open_suspends
    assert blocked_by(c, Action.BUILD_PACK)
    c2 = at(c, replace(facts, parcel_lineage_open=False), T0 + timedelta(days=40))
    assert c2.open_suspends == ()


def test_person_recorded_deceased_turns_out_alive() -> None:
    facts = clean_facts(deaths=(DeathFact("p1", DateRange.point(date(2010, 5, 1)), True, AliveClaim.OPEN),))
    c = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=40))
    assert SuspendKind.ALIVE_CLAIM_OPEN in c.open_suspends
    resolved = replace(facts, deaths=(replace(facts.deaths[0], alive_claim=AliveClaim.RESOLVED),))
    assert at(c, resolved, T0 + timedelta(days=40)).open_suspends == ()


# ---- notice and objection ----


def test_notice_report_states() -> None:
    n = served(("h1",), T0)
    r = check_notice_service(("h1", "h2"), n, (), T0, WINDOW)
    assert r.status is NoticeStatus.NOT_SERVED and r.unserved == ("h2",)
    n2 = served(("h1", "h2"), T0)
    assert (
        check_notice_service(("h1", "h2"), n2, (), T0 + timedelta(days=WINDOW), WINDOW).status
        is NoticeStatus.WINDOW_OPEN
    )
    assert (
        check_notice_service(("h1", "h2"), n2, (), T0 + timedelta(days=WINDOW + 1), WINDOW).status
        is NoticeStatus.WINDOW_CLOSED
    )


def test_no_heirs_refuses() -> None:
    with pytest.raises(Refusal) as e:
        check_notice_service((), (), (), T0, WINDOW)
    assert e.value.code is R.NO_HEIRS_TO_NOTICE


def test_unserved_heir_blocks_pack_and_submit() -> None:
    facts = clean_facts(notices=served(("h1",), T0))
    c = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=40))
    assert SuspendKind.AWAITING_NOTICE_SERVICE in c.open_suspends
    assert blocked_by(c, Action.BUILD_PACK) and blocked_by(c, Action.SUBMIT)


def test_one_objection_is_not_a_veto() -> None:
    day = T0 + timedelta(days=40)
    facts = clean_facts(objections=(Objection("h2", T0 + timedelta(days=5)),))
    case = drive_to(Phase.SUBMITTED, facts, day)  # pack and submission proceed despite the objection
    assert SuspendKind.OBJECTION_UNDECIDED in case.open_suspends
    assert not blocked_by(case, Action.SUBMIT)
    # authority decides it; the case resumes with no consent from anyone
    decided = replace(facts, objections=(Objection("h2", T0, day),), order_recorded_on=day)
    done = drive_to(Phase.ORDER_RECORDED, decided, day)
    assert SuspendKind.OBJECTION_UNDECIDED not in done.open_suspends


def test_silent_heirs_after_window_do_not_block() -> None:
    facts = clean_facts()
    c = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=WINDOW + 1))
    assert c.open_suspends == ()


def test_window_open_blocks_submit_only() -> None:
    c = at(Case(phase=Phase.NOTICE), clean_facts(), T0 + timedelta(days=5))
    assert c.open_suspends == (SuspendKind.OBJECTION_WINDOW_OPEN,)
    assert blocked_by(c, Action.SUBMIT) and not blocked_by(c, Action.BUILD_PACK)


def test_no_consent_concept_in_lifecycle() -> None:
    names = {k.value for k in SuspendKind} | {f for f in CaseFacts.__dataclass_fields__}
    assert not any("consent" in n for n in names)


# ---- minor stop scoped to alienation ----


def test_widow_with_minor_children_can_record_without_alienating() -> None:
    day = T0 + timedelta(days=40)
    facts = clean_facts(
        heir_ids=("widow", "child1", "child2"),
        notices=served(("widow", "child1", "child2"), T0),
        has_minor_heir=True,
        alienation_intended=False,
    )
    case = drive_to(Phase.SUBMITTED, facts, day)
    assert case.open_suspends == (SuspendKind.AWAITING_ORDER,)
    assert can(case, facts, ctx(day, case.phase), Action.SUBMIT)


def test_minor_stop_applies_to_alienation_only() -> None:
    day = T0 + timedelta(days=40)
    facts = clean_facts(has_minor_heir=True, alienation_intended=True)
    c = at(Case(phase=Phase.NOTICE), facts, day)
    assert SuspendKind.ALIENATION_COURT_PERMISSION in c.open_suspends
    assert not can(c, facts, ctx(day, c.phase), Action.ALIENATE)
    assert can(c, facts, ctx(day, c.phase), Action.BUILD_PACK)
    ok = replace(facts, court_permission_on_file=True)
    assert can(c, ok, ctx(day, c.phase), Action.ALIENATE)


# ---- clocks ----


def test_appeal_runs_from_order_date_not_event_date() -> None:
    order = date(2026, 3, 1)
    facts = clean_facts(order_recorded_on=order)
    inside = at(Case(phase=Phase.ORDER_RECORDED), facts, order + timedelta(days=APPEAL))
    assert SuspendKind.APPEAL_PERIOD_RUNNING in inside.open_suspends
    outside = at(inside, facts, order + timedelta(days=APPEAL + 1))
    assert SuspendKind.APPEAL_PERIOD_RUNNING not in outside.open_suspends
    # event date (death 2010) would have long expired; it must play no part
    assert date(2010, 5, 1) + timedelta(days=APPEAL) < order


def test_appeal_decided_early_resumes() -> None:
    order = date(2026, 3, 1)
    facts = clean_facts(order_recorded_on=order, appeal_resolved=True)
    assert at(Case(phase=Phase.ORDER_RECORDED), facts, order).open_suspends == ()


def test_clock_uses_authority_date_and_never_falls_back() -> None:
    d = EventDates(alleged_occurred_on=date(2004, 1, 1), authority_recorded_on=date(2026, 3, 1))
    assert rule_selection_date(d) == date(2004, 1, 1)
    assert clock_start(d) == date(2026, 3, 1)
    assert clock_end(d, 60) == date(2026, 4, 30)
    with pytest.raises(Refusal) as e:
        clock_start(EventDates(alleged_occurred_on=date(2004, 1, 1)))
    assert e.value.code is R.CLOCK_NOT_STARTED


def test_time_is_injected_same_facts_different_today() -> None:
    facts = clean_facts()
    early = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=1))
    late = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=100))
    assert early.open_suspends != late.open_suspends


# ---- single-name NOC ----


def test_single_name_noc_refused_by_default() -> None:
    with pytest.raises(Refusal) as e:
        authorise_single_name_packet(NocEvidence())
    assert e.value.code is R.SINGLE_NAME_NOC_REFUSED
    assert "relinquishment" in e.value.reason


def test_single_name_allowed_only_with_instrument() -> None:
    assert (
        authorise_single_name_packet(NocEvidence(registered_relinquishment_on_file=True))
        is SingleNameBasis.REGISTERED_RELINQUISHMENT
    )
    assert authorise_single_name_packet(NocEvidence(court_order_on_file=True)) is SingleNameBasis.COURT_ORDER
    assert authorise_single_name_packet(NocEvidence(True, True)) is SingleNameBasis.COURT_ORDER


# ---- properties ----


@given(st.integers(0, 200), st.booleans(), st.booleans())
def test_reconcile_is_idempotent(days: int, objection: bool, minor: bool) -> None:
    facts = clean_facts(
        objections=(Objection("h1", T0),) if objection else (), has_minor_heir=minor, alienation_intended=minor
    )
    once = at(Case(phase=Phase.NOTICE), facts, T0 + timedelta(days=days))
    twice = at(once, facts, T0 + timedelta(days=days))
    assert once.open_suspends == twice.open_suspends
    assert twice.history == once.history


# ---- periods are configured data; absence refuses ----


def test_unconfigured_notice_window_refuses_not_defaults() -> None:
    empty = EvalContext(T0 + timedelta(days=5), Phase.NOTICE, J, DictPeriods({}))
    with pytest.raises(Refusal) as e:
        reconcile(Case(phase=Phase.NOTICE), clean_facts(), empty)
    assert e.value.code is R.PERIOD_NOT_CONFIGURED


def test_unconfigured_appeal_period_refuses() -> None:
    only_notice = DictPeriods({(J, PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS): WINDOW})
    c = EvalContext(T0, Phase.ORDER_RECORDED, J, only_notice)
    with pytest.raises(Refusal) as e:
        reconcile(Case(phase=Phase.ORDER_RECORDED), clean_facts(order_recorded_on=T0), c)
    assert e.value.code is R.PERIOD_NOT_CONFIGURED


def test_period_configured_for_other_jurisdiction_does_not_leak() -> None:
    with pytest.raises(Refusal) as e:
        require_period(PERIODS, "MH", PeriodKey.APPEAL_DAYS)
    assert e.value.code is R.PERIOD_NOT_CONFIGURED


@pytest.mark.parametrize("bad", [0, -3, True, 2.5])
def test_malformed_period_refuses(bad: object) -> None:
    src = DictPeriods({(J, PeriodKey.APPEAL_DAYS): bad})  # type: ignore[dict-item]
    with pytest.raises(Refusal) as e:
        require_period(src, J, PeriodKey.APPEAL_DAYS)
    assert e.value.code is R.PERIOD_INVALID


def test_early_phases_need_no_period() -> None:
    nothing = EvalContext(T0, Phase.INTAKE, J, DictPeriods({}))
    assert reconcile(Case(), clean_facts(), nothing).open_suspends == ()


# ---- service mode set is an assumption; unknown refuses ----


def test_unrecognised_service_mode_refuses_at_parse() -> None:
    assert parse_service_mode("postal") is ServiceMode.POSTAL
    with pytest.raises(Refusal) as e:
        parse_service_mode("whatsapp")
    assert e.value.code is R.UNRECOGNISED_SERVICE_MODE


def test_unrecognised_mode_on_record_refuses_not_passes() -> None:
    bad = (NoticeRecord("h1", T0, "whatsapp"),)  # type: ignore[arg-type]
    with pytest.raises(Refusal) as e:
        check_notice_service(("h1",), bad, (), T0 + timedelta(days=100), WINDOW)
    assert e.value.code is R.UNRECOGNISED_SERVICE_MODE
