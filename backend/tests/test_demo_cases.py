"""End-to-end walk of the four demonstration cases through the domain core (no DB, no network)."""

import importlib.util
import json
import sys
from pathlib import Path

import banned_words
import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("demo_cases", ROOT / "scripts" / "demo_cases.py")
assert _spec and _spec.loader
demo = importlib.util.module_from_spec(_spec)
sys.modules["demo_cases"] = demo
_spec.loader.exec_module(demo)

FIGURE_KEYS = {"share", "shares", "portion", "fraction", "percent", "figure", "amount"}


def _keys(v: object) -> set[str]:
    if isinstance(v, dict):
        return set(v) | {k for x in v.values() for k in _keys(x)}
    if isinstance(v, list):
        return {k for x in v for k in _keys(x)}
    return set()


def test_case1_resolves_with_default_pack_and_no_figure() -> None:
    out = demo.case1_resolves()
    assert out["route"]["module"] == "ka.hsa_intestate.post_2005"
    assert out["route"]["rule_selection_date"] == "2012-03-12"
    assert out["route"]["property_character"] == "UNDETERMINED"
    pack = out["default_pack"]
    assert pack["evidence_card"] == [
        "A document exists", "An office recorded an entry", "The entry does not settle who holds the right"]
    banner = pack["mutation_banner"]
    assert [q["source"] for q in banner["quotes"]] == [
        "Bhimabai Mahadeo Kambekar", "Karam Singh v. Amarjit Singh, 2025 INSC 1238"]
    assert not (_keys(pack) & FIGURE_KEYS)
    assert out["gated_figure"] == {"available": False, "unmet_count": 14}
    assert banned_words.scan_serialised(pack) == []


def test_case2_refuses_by_name_provision_and_remedy() -> None:
    out = demo.case2_refuses_by_name()
    assert len(out["refusals"]) == 1
    r = out["refusals"][0]
    assert r["code"] == "SCHEDULED_TRIBE_EXCLUDED"
    assert "s.2(2)" in r["rests_on"] and "Hindu Succession Act 1956" in r["rests_on"]
    assert "notification" in r["resolving_document"]  # what would resolve it
    assert out["case_phase"] == "refused" and out["advance_after_refusal"] == "CASE_TERMINAL"
    assert banned_words.scan_serialised(out) == []


def test_case3_suspends_then_resumes_with_rule_reselected() -> None:
    out = demo.case3_suspends_and_resumes()
    a, b, c = out["steps"]
    assert (a["governing_rule"], a["open_suspends"], a["can_advance"]) == ("ka.hsa_intestate.post_2005", [], True)
    assert (b["governing_rule"], b["open_suspends"], b["can_advance"]) == (None, ["awaiting_route"], False)
    assert (c["governing_rule"], c["open_suspends"], c["can_advance"]) == ("ka.hsa_intestate.post_2005", [], True)
    assert out["previous_rule_at_correction"] == "ka.hsa_intestate.post_2005"
    assert out["route_refusal_for_early_date"][0]["code"] == "KARNATAKA_S6A_UNVERIFIED"
    assert out["advance_while_suspended"] == {"code": "CASE_SUSPENDED", "detail": "blocked by: awaiting_route"}
    assert "suspend_resumed: awaiting_route" in out["history"]


def test_case4_alienation_suspend_does_not_block_widow_recording() -> None:
    out = demo.case4_widow_minors_not_blocked()
    assert out["open_suspends"] == ["alienation_court_permission"]
    assert out["permitted"]["alienate"] is False
    assert all(v for k, v in out["permitted"].items() if k != "alienate")
    assert out["after_court_permission"] == {"alienate": True}


def test_seed_is_idempotent_and_deterministic(tmp_path: Path) -> None:
    target = tmp_path / "out.json"
    first = demo.run_all()
    assert demo.write_if_changed(first, target) is True
    before = target.read_bytes()
    assert demo.write_if_changed(demo.run_all(), target) is False
    assert target.read_bytes() == before
    assert json.loads(before) == json.loads(json.dumps(first))


def test_committed_output_matches_current_run() -> None:
    committed = json.loads(demo.OUT.read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(demo.run_all()))


@pytest.mark.skip(reason="HTTP-WALK-PENDING-G1: create the four cases over HTTP and assert the same outputs once the "
                         "G1 wiring exposes route/refusal/suspend endpoints; only GET /cases/{id}/pack exists today")
def test_http_walk_of_four_cases() -> None:
    raise AssertionError("pending G1 endpoints")
