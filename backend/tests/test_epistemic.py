"""Belnap state: join table and the CONTESTED invariant."""
import itertools

from hypothesis import given
from hypothesis import strategies as st

from app.domain.epistemic import EpistemicState as S
from app.domain.epistemic import join, state_from_stances
from app.domain.evidence import Stance

states = st.sampled_from(S)


def test_join_table() -> None:
    assert join(S.UNKNOWN, S.SUPPORTED) is S.SUPPORTED
    assert join(S.UNKNOWN, S.CONTRADICTED) is S.CONTRADICTED
    assert join(S.SUPPORTED, S.CONTRADICTED) is S.CONTESTED
    assert join(S.CONTRADICTED, S.SUPPORTED) is S.CONTESTED
    assert all(join(S.CONTESTED, s) is S.CONTESTED for s in S)
    assert all(join(s, s) is s for s in S)


def test_state_from_stances() -> None:
    assert state_from_stances([]) is S.UNKNOWN
    assert state_from_stances([Stance.SUPPORTS, Stance.SUPPORTS]) is S.SUPPORTED
    assert state_from_stances([Stance.CONTRADICTS]) is S.CONTRADICTED
    assert state_from_stances([Stance.SUPPORTS, Stance.CONTRADICTS]) is S.CONTESTED


def test_join_is_a_semilattice_exhaustively() -> None:
    for a, b, c in itertools.product(S, repeat=3):
        assert join(a, b) is join(b, a)
        assert join(join(a, b), c) is join(a, join(b, c))


@given(states, st.lists(states, max_size=20))
def test_contested_never_leaves_contested_under_any_join_sequence(start: S, rest: list[S]) -> None:
    state = S.CONTESTED
    for s in [start, *rest]:
        state = join(state, s)
        assert state is S.CONTESTED
