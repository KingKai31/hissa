#!/usr/bin/env python
"""Four demonstration cases walked through the domain core. Synthetic people only; no DB, no env, no network.

    python scripts/demo_cases.py            # prints the walk and writes data/demo/cases_output.json if changed

Idempotent: output is a pure function of the fixtures below (fixed dates, fixed ids, no wall clock) and the file
is rewritten only when its bytes would differ. Reads data/legal (read-only); never reads or writes settings.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.application.case_routing import CaseRouteFacts, RouterRuleSelector
from app.domain.clocks import DateRange
from app.domain.lifecycle import (
    Case,
    advance,
    can,
    correct_death_date,
    reconcile,
    refuse_permanently,
)
from app.domain.pack import DefaultPack, MutationBanner, NegativeSearch, standing
from app.domain.phases import Action, Phase
from app.domain.refusals import RefusalCode, RefusalError
from app.domain.router import JurisdictionRouter
from app.domain.routing import (
    LandClass,
    PersonalLaw,
    Refused,
    Resolved,
    SixthSchedule,
    TribalStatus,
)
from app.domain.share_gate import GateFacts, evaluate
from app.domain.suspends import CaseFacts, DeathFact, EvalContext, Recording
from app.infrastructure.rulepack_loader import load_pack, load_periods
from app.interface.pack_json import pack_to_json

LEGAL = ROOT / "data" / "legal"
OUT = ROOT / "data" / "demo" / "cases_output.json"
TODAY = date(2026, 1, 1)  # injected; never the wall clock
ISSUED = datetime(2026, 1, 1, tzinfo=timezone.utc)

# Synthetic fixtures. Names are invented; ids are fixed so output is stable.
FIXTURES = {
    "case1": {"id": "00000000-0000-4000-8000-000000000001", "deceased": "Synthetic Deceased A", "state": "Karnataka",
              "personal_law": "HINDU", "tribal_status": "NOT_SCHEDULED_TRIBE", "death": "2012-03-12"},
    "case2": {"id": "00000000-0000-4000-8000-000000000002", "deceased": "Synthetic Deceased B", "state": "Karnataka",
              "personal_law": "HINDU", "tribal_status": "SCHEDULED_TRIBE", "death": "2012-03-12"},
    "case3": {"id": "00000000-0000-4000-8000-000000000003", "deceased": "Synthetic Deceased C", "state": "Karnataka",
              "personal_law": "HINDU", "tribal_status": "NOT_SCHEDULED_TRIBE", "death": "2012-03-12",
              "corrected_death": "2005-06-01"},
    "case4": {"id": "00000000-0000-4000-8000-000000000004", "deceased": "Synthetic Deceased D", "state": "Karnataka",
              "personal_law": "HINDU", "tribal_status": "NOT_SCHEDULED_TRIBE", "death": "2012-03-12",
              "widow": "Synthetic Widow D", "minors": ["Synthetic Minor D1", "Synthetic Minor D2"]},
}


def _pack_and_router() -> tuple:  # type: ignore[type-arg]
    pack = load_pack(LEGAL)
    return pack, JurisdictionRouter(pack), load_periods(LEGAL, pack)


def _selector(router: JurisdictionRouter, fx: dict[str, object]) -> RouterRuleSelector:
    return RouterRuleSelector(router, CaseRouteFacts(
        str(fx["state"]), LandClass.AGRICULTURAL, PersonalLaw(str(fx["personal_law"])),
        TribalStatus(str(fx["tribal_status"])), SixthSchedule.NO))


def _day(s: str) -> DateRange:
    d = date.fromisoformat(s)
    return DateRange(d, d)


def _refusal_dict(r: object) -> dict[str, object]:
    return {"code": r.code.value, "reason": r.reason, "rests_on": r.rests_on,  # type: ignore[attr-defined]
            "resolving_document": r.resolving_document}  # type: ignore[attr-defined]


def case1_resolves() -> dict[str, object]:
    fx = FIXTURES["case1"]
    _, router, _periods = _pack_and_router()
    out = _selector(router, fx).select(_day(str(fx["death"])))
    assert isinstance(out, Resolved)
    pack = DefaultPack(
        case_id=UUID(str(fx["id"])), issued_at=ISSUED, standing=standing(ISSUED, None, None),
        mutation_banner=MutationBanner(),
        negative_searches=(NegativeSearch("Register of Mutations (synthetic)", date(2025, 12, 1)),))
    gate = evaluate(GateFacts())  # nothing supplied by other streams: every precondition unknown, so unmet
    return {
        "route": {"module": out.module_id, "records_cited": len(out.record_ids),
                  "rule_selection_date": out.rule_selection_date.isoformat(),
                  "property_character": out.property_character,
                  "parked_unverified": [rid for rid, _ in out.parked_unverified]},
        "default_pack": pack_to_json(pack),
        "gated_figure": {"available": gate.open, "unmet_count": len(gate.unmet)},
    }


def case2_refuses_by_name() -> dict[str, object]:
    fx = FIXTURES["case2"]
    _, router, periods = _pack_and_router()
    out = _selector(router, fx).select(_day(str(fx["death"])))
    assert isinstance(out, Refused)
    case = refuse_permanently(Case(), RefusalCode.SCHEDULED_TRIBE_EXCLUDED, TODAY)
    ctx = EvalContext(TODAY, case.phase, "Karnataka", periods)
    try:
        advance(case, CaseFacts(), ctx)
        advance_error = None
    except RefusalError as e:
        advance_error = e.code.value
    return {"refusals": [_refusal_dict(r) for r in out.refusals], "case_phase": case.phase.value,
            "terminal_reason": case.terminal_reason, "advance_after_refusal": advance_error}


def case3_suspends_and_resumes() -> dict[str, object]:
    fx = FIXTURES["case3"]
    _, router, periods = _pack_and_router()
    sel = _selector(router, fx)
    ctx = EvalContext(TODAY, Phase.INTAKE, "Karnataka", periods)
    pid = "deceased"
    facts = CaseFacts(deaths=(DeathFact(pid, None),))
    case = Case()
    steps: list[dict[str, object]] = []

    def snap(label: str, case: Case, facts: CaseFacts, rule: str | None) -> None:
        steps.append({"step": label, "governing_rule": rule, "open_suspends": [k.value for k in case.open_suspends],
                      "can_advance": can(case, facts, ctx, Action.ADVANCE)})

    r1 = correct_death_date(case, facts, pid, _day(str(fx["death"])), sel, ctx)
    snap("death on 2012-03-12", r1.case, r1.facts, r1.new_rule)
    r2 = correct_death_date(r1.case, r1.facts, pid, _day(str(fx["corrected_death"])), sel, ctx)
    snap("corrected to 2005-06-01 (before 2005-09-09)", r2.case, r2.facts, r2.new_rule)
    r3 = correct_death_date(r2.case, r2.facts, pid, _day(str(fx["death"])), sel, ctx)
    snap("corrected back to 2012-03-12", r3.case, r3.facts, r3.new_rule)
    pre = sel.select(_day(str(fx["corrected_death"])))
    try:
        advance(r2.case, r2.facts, ctx)
        blocked = None
    except RefusalError as e:
        blocked = {"code": e.code.value, "detail": e.refusal.detail}
    return {"steps": steps, "previous_rule_at_correction": r2.previous_rule,
            "route_refusal_for_early_date": [_refusal_dict(r) for r in pre.refusals] if isinstance(pre, Refused) else None,
            "advance_while_suspended": blocked, "history": [f"{h.kind}: {h.detail}" for h in r3.case.history]}


def case4_widow_minors_not_blocked() -> dict[str, object]:
    fx = FIXTURES["case4"]
    _, _router, periods = _pack_and_router()
    ctx = EvalContext(TODAY, Phase.HEIR_GRAPH, "Karnataka", periods)
    pid = "deceased"
    facts = CaseFacts(
        deaths=(DeathFact(pid, _day(str(fx["death"])), in_heir_graph=True),),
        governing_rules=((pid, "ka.hsa_intestate.post_2005"),),
        heir_ids=("widow", "minor1", "minor2"),
        heir_recording=(("widow", Recording.PENDING),),
        has_minor_heir=True, alienation_intended=True)
    case = reconcile(Case(phase=Phase.HEIR_GRAPH), facts, ctx)
    return {"open_suspends": [k.value for k in case.open_suspends],
            "permitted": {a.value: can(case, facts, ctx, a) for a in Action},
            "after_court_permission": {
                a.value: can(case, replace(facts, court_permission_on_file=True), ctx, a) for a in (Action.ALIENATE,)}}


def run_all() -> dict[str, object]:
    return {"case1_resolves": case1_resolves(), "case2_refuses_by_name": case2_refuses_by_name(),
            "case3_suspends_and_resumes": case3_suspends_and_resumes(),
            "case4_widow_minors": case4_widow_minors_not_blocked()}


def write_if_changed(data: dict[str, object], path: Path = OUT) -> bool:
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


if __name__ == "__main__":
    result = run_all()
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    print("written" if write_if_changed(result) else "unchanged", OUT.relative_to(ROOT))
