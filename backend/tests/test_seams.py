"""Cross-stream seams: one refusal catalogue, rule-pack periods, router-backed rule selection."""

import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.application.case_routing import CaseRouteFacts, RouterRuleSelector
from app.domain.clocks import DateRange
from app.domain.lifecycle import Case, correct_death_date, reconcile
from app.domain.periods import PeriodKey
from app.domain.periodtable import build_period_table
from app.domain.phases import Phase
from app.domain.refusals import CATALOGUE, Refusal, RefusalCode, RefusalError, build_refusal, refuse
from app.domain.router import JurisdictionRouter
from app.domain.routing import LandClass, PersonalLaw, Refused, Resolved, SixthSchedule, TribalStatus
from app.domain.rulepack import PackError, RecordKind
from app.domain.share_gate import REASONS, Precondition
from app.domain.suspends import CaseFacts, DeathFact, EvalContext, SuspendKind
from app.infrastructure.rulepack_loader import LEDGER_NAME, MANIFEST_NAME, PERIODS_NAME, load_pack, load_periods

LEGAL = Path(__file__).resolve().parents[2] / "data" / "legal"
PACK = load_pack(LEGAL)
ROUTER = JurisdictionRouter(PACK)
KA = CaseRouteFacts(
    "Karnataka", LandClass.AGRICULTURAL, PersonalLaw.HINDU, TribalStatus.NOT_SCHEDULED_TRIBE, SixthSchedule.NO
)
SELECTOR = RouterRuleSelector(ROUTER, KA)
KA_POST = "ka.hsa_intestate.post_2005"
T0 = date(2026, 1, 1)
CITED = next(r.record_id for r in PACK.of_kind(RecordKind.EXECUTABLE))


# ---- (a) one refusal type, one catalogue ----
def test_every_code_is_catalogued_unique_and_upper_snake() -> None:
    assert set(CATALOGUE) == set(RefusalCode)
    assert all(c.value == c.name and c.value.isupper() for c in RefusalCode)


def test_gate_preconditions_are_catalogue_codes_with_one_reason_source() -> None:
    assert {RefusalCode(p.value) for p in Precondition} == {c for c in RefusalCode if c.name.startswith("GATE_")}
    assert all(REASONS[p] == CATALOGUE[RefusalCode(p.value)].reason for p in Precondition)


def test_lifecycle_raises_the_catalogue_type_with_detail() -> None:
    with pytest.raises(RefusalError) as e:
        reconcile(
            Case(phase=Phase.NOTICE),
            CaseFacts(heir_ids=("h",)),
            EvalContext(T0, Phase.NOTICE, "Karnataka", load_periods(LEGAL, PACK)),
        )
    assert isinstance(e.value.refusal, Refusal) and e.value.code is RefusalCode.PERIOD_NOT_CONFIGURED
    assert e.value.refusal.rests_on and "Karnataka" in (e.value.refusal.detail or "")
    assert refuse(RefusalCode.CASE_TERMINAL).refusal == build_refusal(RefusalCode.CASE_TERMINAL)


def test_no_second_refusal_module_remains() -> None:
    assert not (Path(__file__).resolve().parents[1] / "app" / "domain" / "lifecycle_refusals.py").exists()


# ---- (b) periods through the rule-pack loader ----
def test_shipped_periods_file_is_empty_so_every_lookup_refuses() -> None:
    table = load_periods(LEGAL, PACK)
    assert table.entries == ()
    assert all(table.get(j, k) is None for j in ("Karnataka", "Maharashtra") for k in PeriodKey)
    ctx = EvalContext(T0 + timedelta(days=400), Phase.ORDER_RECORDED, "Karnataka", table)
    with pytest.raises(RefusalError) as e:
        reconcile(Case(phase=Phase.ORDER_RECORDED), CaseFacts(order_recorded_on=T0), ctx)
    assert e.value.code is RefusalCode.PERIOD_NOT_CONFIGURED


def _entry(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "jurisdiction": "Karnataka",
        "key": "appeal_days",
        "days": 60,
        "verification_status": "VERIFIED",
        "source_record_id": CITED,
    }
    base.update(kw)
    return base


def test_verified_period_cites_a_pack_record_and_resolves_by_jurisdiction() -> None:
    table = build_period_table([_entry()], PACK)
    assert table.get("karnataka", PeriodKey.APPEAL_DAYS) == 60
    assert table.get("Maharashtra", PeriodKey.APPEAL_DAYS) is None
    assert table.get("Atlantis", PeriodKey.APPEAL_DAYS) is None


def test_unverified_period_is_held_but_never_returned() -> None:
    table = build_period_table([_entry(verification_status="UNVERIFIED", source_record_id=None)], PACK)
    assert len(table.entries) == 1 and table.get("Karnataka", PeriodKey.APPEAL_DAYS) is None


@pytest.mark.parametrize(
    "bad",
    [
        _entry(source_record_id="Karnataka:KLRA:129"),
        _entry(source_record_id=None),
        _entry(days=0),
        _entry(days=True),
        _entry(key="notice_days"),
        _entry(jurisdiction="Atlantis"),
        _entry(verification_status="MAYBE"),
        {"jurisdiction": "Karnataka"},
    ],
)
def test_malformed_period_entry_stops_startup(bad: dict[str, object]) -> None:
    with pytest.raises(PackError):
        build_period_table([bad], PACK)


def test_duplicate_period_entries_stop_startup() -> None:
    with pytest.raises(PackError):
        build_period_table([_entry(), _entry(days=90)], PACK)


def test_missing_periods_file_stops_startup(tmp_path: Path) -> None:
    for n in (LEDGER_NAME, MANIFEST_NAME):
        shutil.copy(LEGAL / n, tmp_path / n)
    with pytest.raises(PackError):
        load_periods(tmp_path, PACK)
    (tmp_path / PERIODS_NAME).write_text(json.dumps({"periods": "x"}))
    with pytest.raises(PackError):
        load_periods(tmp_path, PACK)


def test_a_verified_period_from_the_loader_drives_the_lifecycle(tmp_path: Path) -> None:
    for n in (LEDGER_NAME, MANIFEST_NAME):
        shutil.copy(LEGAL / n, tmp_path / n)
    entries = [
        _entry(key=k.value, days=d)
        for k, d in ((PeriodKey.APPEAL_DAYS, 60), (PeriodKey.NOTICE_OBJECTION_WINDOW_DAYS, 30))
    ]
    (tmp_path / PERIODS_NAME).write_text(json.dumps({"periods": entries}))
    table = load_periods(tmp_path, PACK)
    order = date(2026, 3, 1)
    facts = CaseFacts(order_recorded_on=order)
    case = Case(phase=Phase.ORDER_RECORDED)
    inside = reconcile(case, facts, EvalContext(order + timedelta(days=60), Phase.ORDER_RECORDED, "Karnataka", table))
    after = reconcile(inside, facts, EvalContext(order + timedelta(days=61), Phase.ORDER_RECORDED, "Karnataka", table))
    assert SuspendKind.APPEAL_PERIOD_RUNNING in inside.open_suspends
    assert SuspendKind.APPEAL_PERIOD_RUNNING not in after.open_suspends


# ---- (c) rule selector wired to the router, end to end ----
def test_selector_returns_router_types_and_uses_the_alleged_date_only() -> None:
    post = SELECTOR.select(DateRange.point(date(2010, 5, 1)))
    assert isinstance(post, Resolved) and post.module_id == KA_POST and post.rule_selection_date == date(2010, 5, 1)
    pre = SELECTOR.select(DateRange.point(date(2000, 1, 1)))
    assert isinstance(pre, Refused) and pre.primary.code is RefusalCode.KARNATAKA_S6A_UNVERIFIED
    span = SELECTOR.select(DateRange(date(2005, 9, 8), date(2005, 9, 9)))
    assert isinstance(span, Refused) and span.primary.code is RefusalCode.DATE_RANGE_SPANS_BOUNDARY
    assert isinstance(SELECTOR.select(DateRange(date(2005, 9, 9), date(2005, 9, 10))), Resolved)


def test_death_date_corrected_across_9_sep_2005_changes_the_governing_rule() -> None:
    facts = CaseFacts(
        deaths=(DeathFact("p1", DateRange.point(date(2010, 5, 1)), in_heir_graph=True),),
        governing_rules=(("p1", KA_POST),),
    )
    ctx = EvalContext(T0, Phase.HEIR_GRAPH, "Karnataka", load_periods(LEGAL, PACK))
    case = reconcile(Case(phase=Phase.HEIR_GRAPH), facts, ctx)
    assert case.open_suspends == ()
    moved = correct_death_date(case, facts, "p1", DateRange.point(date(2005, 9, 8)), SELECTOR, ctx)
    assert moved.previous_rule == KA_POST and moved.new_rule is None
    assert dict(moved.facts.governing_rules) == {}
    assert SuspendKind.AWAITING_ROUTE in moved.case.open_suspends
    assert "refused(KARNATAKA_S6A_UNVERIFIED)" in moved.case.history[-2].detail + moved.case.history[-1].detail
    again = correct_death_date(moved.case, moved.facts, "p1", DateRange.point(date(2005, 9, 9)), SELECTOR, ctx)
    assert again.new_rule == KA_POST and again.case.open_suspends == ()
