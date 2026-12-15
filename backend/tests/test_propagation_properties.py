"""Property-based tests of the propagation algebra."""
from contextlib import suppress

from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.epistemic import EpistemicState as S
from app.domain.epistemic import Standing
from app.domain.evidence import Stance
from app.domain.evidence_profile import EvidenceProfile, Ordering, Question, compare, meet
from app.domain.propagation import CycleError, EvidenceGraph, NodeKind, PathRefusal, PathStrength
from tests.test_evidence_profile import profiles

N = 6
ids = st.integers(0, N - 1).map(lambda i: f"n{i}")
operation = st.one_of(
    st.tuples(st.just("dep"), ids, ids),
    st.tuples(st.just("record"), ids, st.sampled_from(Stance)),
    st.tuples(st.just("stale"), ids),
)
operations = st.lists(operation, max_size=40)


def _single(g: EvidenceGraph, node: str) -> list[PathStrength]:
    result = g.path_strengths(node)
    assert not isinstance(result, PathRefusal)
    return result


def fresh() -> EvidenceGraph:
    g = EvidenceGraph()
    for i in range(N):
        g.add_node(f"n{i}", NodeKind.FACT)
    return g


def apply(g: EvidenceGraph, op: tuple[object, ...]) -> None:
    if op[0] == "dep":
        with suppress(CycleError):
            g.add_dependency(str(op[1]), str(op[2]))
    elif op[0] == "record":
        assert isinstance(op[2], Stance)
        g.record(str(op[1]), op[2])
    else:
        g.mark_stale(str(op[1]))


@settings(max_examples=300)
@given(operations)
def test_contested_never_collapses_under_any_operation_sequence(ops: list[tuple[object, ...]]) -> None:
    g = fresh()
    contested: set[str] = set()
    for op in ops:
        apply(g, op)
        for n in contested:
            assert g.effective_state(n) is Standing.CONTESTED
        contested |= {f"n{i}" for i in range(N) if g.effective_state(f"n{i}") is Standing.CONTESTED}


@settings(max_examples=300)
@given(operations)
def test_cone_is_acyclic_and_cycle_error_is_exact(ops: list[tuple[object, ...]]) -> None:
    g = fresh()
    edges: set[tuple[str, str]] = set()

    def reaches(src: str, dst: str) -> bool:
        seen, stack = set(), [src]
        while stack:
            cur = stack.pop()
            if cur == dst:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(p for d, p in edges if d == cur)
        return False

    for op in ops:
        if op[0] == "dep":
            d, p = str(op[1]), str(op[2])
            closes_cycle = reaches(p, d)
            try:
                g.add_dependency(d, p)
                assert not closes_cycle
                edges.add((d, p))
            except CycleError:
                assert closes_cycle
        else:
            apply(g, op)
    order = g.topological_order()
    assert sorted(order) == sorted(f"n{i}" for i in range(N))
    position = {n: i for i, n in enumerate(order)}
    assert all(position[p] < position[d] for d, p in edges)
    assert all(d not in g.cone(p) for d, p in edges)


@settings(max_examples=300)
@given(operations)
def test_staleness_is_monotone_and_closed_over_dependents(ops: list[tuple[object, ...]]) -> None:
    g = fresh()
    edges: set[tuple[str, str]] = set()
    previous: frozenset[str] = frozenset()
    for op in ops:
        apply(g, op)
        if op[0] == "dep" and op[1] != op[2] and str(op[2]) in g.cone(str(op[1])):
            edges.add((str(op[1]), str(op[2])))
        now = g.stale_nodes()
        assert previous <= now
        previous = now
        assert all(d in now for d, p in edges if p in now)


@given(st.lists(profiles, min_size=1, max_size=8), st.sampled_from(Question))
def test_strength_is_monotone_non_increasing_along_a_path(chain: list[EvidenceProfile], q: Question) -> None:
    running = chain[0]
    for nxt in chain[1:]:
        extended = meet(running, nxt)
        assert compare(extended, running, q) in (Ordering.LESS, Ordering.EQUAL)
        running = extended
    g = EvidenceGraph()
    for i, p in enumerate(chain):
        g.add_node(f"p{i}", NodeKind.EVIDENCE, p)
        if i:
            g.add_dependency(f"p{i}", f"p{i - 1}")
    previous: EvidenceProfile | None = None
    for i in range(len(chain)):
        (path,) = _single(g, f"p{i}")
        assert path.profile is not None
        if previous is not None:
            assert compare(path.profile, previous, q) in (Ordering.LESS, Ordering.EQUAL)
        previous = path.profile


@settings(max_examples=300)
@given(operations)
def test_contradicted_in_cone_never_reads_supported(ops: list[tuple[object, ...]]) -> None:
    g = fresh()
    for op in ops:
        apply(g, op)
        for i in range(N):
            node = f"n{i}"
            if any(g.own_state(c) is S.CONTRADICTED for c in g.cone(node)):
                assert g.effective_state(node) is not Standing.SUPPORTED
            if g.is_contested(node):
                assert g.effective_state(node) is Standing.CONTESTED
