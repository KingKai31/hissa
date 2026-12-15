"""Propagation: per-path strength, contested cone, staleness, hard cycle errors."""
from dataclasses import replace

import pytest

from app.domain import propagation
from app.domain.epistemic import EpistemicState as S
from app.domain.epistemic import Standing
from app.domain.evidence import Stance
from app.domain.evidence_profile import Authenticity, Directness, Question, SourceClass
from app.domain.propagation import (
    PATH_LIMIT_REFUSAL_CODE,
    CycleError,
    EvidenceGraph,
    NodeKind,
    PathRefusal,
    PathStrength,
    UnknownNodeError,
)
from tests.test_evidence_profile import BASE

STRONG = BASE
WEAK_ORAL = replace(
    BASE, source_class=SourceClass.ORAL_STATEMENT, authenticity=Authenticity.UNCHECKED, directness=Directness.HEARSAY
)


def test_unrelated_weak_fact_does_not_degrade_other_conclusions() -> None:
    g = EvidenceGraph()
    g.add_node("deed", NodeKind.EVIDENCE, STRONG)
    g.add_node("oral", NodeKind.EVIDENCE, WEAK_ORAL)
    g.add_node("conclusion_a", NodeKind.FACT)
    g.add_node("conclusion_b", NodeKind.FACT)
    g.add_dependency("conclusion_a", "deed")
    g.add_dependency("conclusion_b", "oral")
    assert [s.profile for s in _paths(g, "conclusion_a")] == [STRONG]
    assert [s.profile for s in _paths(g, "conclusion_b")] == [WEAK_ORAL]


def test_weak_link_on_the_same_path_does_degrade() -> None:
    g = EvidenceGraph()
    g.add_node("deed", NodeKind.EVIDENCE, STRONG)
    g.add_node("oral", NodeKind.EVIDENCE, WEAK_ORAL)
    g.add_node("c", NodeKind.FACT)
    g.add_dependency("oral", "deed")
    g.add_dependency("c", "oral")
    (only,) = _paths(g, "c")
    assert only.path == ("deed", "oral", "c")
    assert only.profile is not None
    assert only.profile.source_class is SourceClass.COMPOSITE
    assert only.profile.authenticity is Authenticity.UNCHECKED


def test_each_proof_path_is_reported_separately() -> None:
    g = EvidenceGraph()
    g.add_node("deed", NodeKind.EVIDENCE, STRONG)
    g.add_node("oral", NodeKind.EVIDENCE, WEAK_ORAL)
    g.add_node("c", NodeKind.FACT)
    g.add_dependency("c", "deed")
    g.add_dependency("c", "oral")
    by_path = {s.path: s.profile for s in _paths(g, "c")}
    assert by_path == {("deed", "c"): STRONG, ("oral", "c"): WEAK_ORAL}
    assert g.strongest("c", Question.TITLE) == [STRONG]


def test_contested_flag_is_union_over_cone_only() -> None:
    g = EvidenceGraph()
    for n in ("a", "b", "c", "other"):
        g.add_node(n, NodeKind.FACT)
    g.add_dependency("c", "b")
    g.add_dependency("b", "a")
    g.record("a", Stance.SUPPORTS)
    g.record("a", Stance.CONTRADICTS)
    assert g.effective_state("c") is Standing.CONTESTED
    assert g.effective_state("b") is Standing.CONTESTED
    assert g.effective_state("other") is Standing.UNKNOWN
    assert g.own_state("c") is S.UNKNOWN


def test_record_never_lowers_contested() -> None:
    g = EvidenceGraph()
    g.add_node("a", NodeKind.FACT)
    g.record("a", Stance.SUPPORTS)
    g.record("a", Stance.CONTRADICTS)
    assert g.record("a", Stance.SUPPORTS) is S.CONTESTED
    assert g.record("a", Stance.CONTRADICTS) is S.CONTESTED


def test_staleness_reaches_every_dependent_kind_and_not_premises() -> None:
    g = EvidenceGraph()
    g.add_node("ev", NodeKind.EVIDENCE)
    g.add_node("check", NodeKind.CHECK)
    g.add_node("proj", NodeKind.PROJECTION)
    g.add_node("pack", NodeKind.PACK)
    g.add_node("unrelated", NodeKind.PACK)
    g.add_dependency("check", "ev")
    g.add_dependency("proj", "check")
    g.add_dependency("pack", "proj")
    assert g.mark_stale("ev") == {"ev", "check", "proj", "pack"}
    assert not g.is_stale("unrelated")
    assert g.mark_stale("ev") == frozenset()
    g2 = EvidenceGraph()
    g2.add_node("p", NodeKind.EVIDENCE)
    g2.add_node("d", NodeKind.PACK)
    g2.add_dependency("d", "p")
    g2.mark_stale("d")
    assert not g2.is_stale("p")


def test_dependency_on_stale_premise_is_stale_immediately() -> None:
    g = EvidenceGraph()
    g.add_node("p", NodeKind.EVIDENCE)
    g.add_node("d", NodeKind.PACK)
    g.mark_stale("p")
    g.add_dependency("d", "p")
    assert g.is_stale("d")


@pytest.mark.parametrize(
    "edges",
    [[("a", "a")], [("a", "b"), ("b", "a")], [("a", "b"), ("b", "c"), ("c", "a")]],
)
def test_cycle_is_a_hard_error_and_leaves_graph_unchanged(edges: list[tuple[str, str]]) -> None:
    g = EvidenceGraph()
    for n in "abc":
        g.add_node(n, NodeKind.FACT)
    with pytest.raises(CycleError):
        for d, p in edges:
            g.add_dependency(d, p)
    assert len(g.topological_order()) == 3


def test_unknown_and_duplicate_nodes_refused() -> None:
    g = EvidenceGraph()
    g.add_node("a", NodeKind.FACT)
    with pytest.raises(UnknownNodeError):
        g.add_dependency("a", "missing")
    with pytest.raises(ValueError, match="already exists"):
        g.add_node("a", NodeKind.FACT)


def test_path_explosion_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(propagation, "MAX_PROOF_PATHS", 2)
    g = EvidenceGraph()
    for n in ("r1", "r2", "r3", "c"):
        g.add_node(n, NodeKind.FACT)
    for r in ("r1", "r2", "r3"):
        g.add_dependency("c", r)
    refusal = g.path_strengths("c")
    assert isinstance(refusal, PathRefusal)
    assert refusal.code == PATH_LIMIT_REFUSAL_CODE
    assert "2" in refusal.reason
    assert g.strongest("c", Question.TITLE) == refusal


def test_conclusion_resting_on_contradicted_premise_is_not_supported() -> None:
    g = EvidenceGraph()
    for n in ("premise", "mid", "c", "bystander"):
        g.add_node(n, NodeKind.FACT)
    g.add_dependency("mid", "premise")
    g.add_dependency("c", "mid")
    g.record("premise", Stance.CONTRADICTS)
    g.record("c", Stance.SUPPORTS)
    assert g.effective_state("premise") is Standing.CONTRADICTED
    assert g.effective_state("c") is Standing.RESTS_ON_CONTRADICTED
    assert g.effective_state("mid") is Standing.RESTS_ON_CONTRADICTED
    assert g.effective_state("bystander") is Standing.UNKNOWN
    g.record("premise", Stance.SUPPORTS)
    assert g.effective_state("c") is Standing.CONTESTED


def _paths(g: EvidenceGraph, node: str) -> list[PathStrength]:
    result = g.path_strengths(node)
    assert not isinstance(result, PathRefusal)
    return result
