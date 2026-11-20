import itertools

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from app.statemachine import (
    EXITS, FORWARD, TERMINAL, Facts, GuardFailed, InvalidTransition, State, check_transition,
)

FULL = Facts(True, 1, 2, 2, 2, True, 2)
PAYLOAD = {"certificate_ref": "C-1", "reason": "x"}


def ok(cur, to, facts=FULL, payload=PAYLOAD):
    try:
        check_transition(cur, to, facts, payload)
        return True
    except (InvalidTransition, GuardFailed):
        return False


@pytest.mark.parametrize("cur,to", FORWARD.items())
def test_valid_forward(cur, to):
    assert ok(cur, to)


@pytest.mark.parametrize("cur", [s for s in State if s not in TERMINAL])
@pytest.mark.parametrize("to", sorted(EXITS, key=str))
def test_valid_exits(cur, to):
    assert ok(cur, to)


def test_every_pair_exhaustive():
    for cur, to in itertools.product(State, State):
        expected = cur not in TERMINAL and (FORWARD.get(cur) == to or to in EXITS)
        assert ok(cur, to) == expected, (cur, to)


def test_invalid_raises_invalid_transition():
    with pytest.raises(InvalidTransition):
        check_transition(State.DRAFT, State.SAMVAD, FULL)
    with pytest.raises(InvalidTransition):
        check_transition(State.CERTIFIED, State.ABANDONED, FULL, PAYLOAD)


GUARD_CASES = [
    (State.DRAFT, State.INTAKE, Facts(False, 1, 2, 2, 2, True), {}),
    (State.INTAKE, State.HEIR_GRAPH, Facts(True, 0, 2, 2, 2, True), {}),
    (State.HEIR_GRAPH, State.REACH, Facts(True, 1, 0, 0, 0, True), {}),
    (State.REACH, State.SAMVAD, Facts(True, 1, 2, 0, 0, True, 0), {}),
    (State.REACH, State.SAMVAD, Facts(True, 1, 2, 2, 2, True, 1), {}),  # one heir un-noticed
    (State.REACH, State.SAMVAD, Facts(True, 1, 0, 0, 0, True, 0), {}),  # no heirs
    (State.SAMVAD, State.PACKET_READY, Facts(True, 1, 2, 2, 1, True), {}),  # one heir unresolved
    (State.SAMVAD, State.PACKET_READY, Facts(True, 1, 0, 0, 0, True), {}),  # no heirs
    (State.PACKET_READY, State.HANDED_OVER, Facts(True, 1, 2, 2, 2, False), {}),
    (State.NOTICE_PERIOD, State.CERTIFIED, FULL, {}),
    (State.NOTICE_PERIOD, State.CERTIFIED, FULL, {"certificate_ref": "  "}),
    (State.INTAKE, State.ABANDONED, FULL, {}),
    (State.INTAKE, State.ROUTED_DLSA, FULL, {"reason": ""}),
]


@pytest.mark.parametrize("cur,to,facts,payload", GUARD_CASES)
def test_guard_blocks(cur, to, facts, payload):
    with pytest.raises(GuardFailed):
        check_transition(cur, to, facts, payload)


facts_st = st.builds(
    Facts, st.booleans(), st.integers(0, 3), st.integers(0, 4), st.integers(0, 4),
    st.integers(0, 4), st.booleans(), st.integers(0, 4),
)


# The property checks a pure function, so per-example wall-clock is meaningless: Hypothesis' default 200 ms
# deadline fires on GC/AV/heap pauses once earlier DB/pandas/opencv tests have run (hence "fails in the full
# run, passes alone"). The autouse DB fixtures are function-scoped, which also trips its fixture health check.
# Assertions and example count are unchanged.
@settings(deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture], max_examples=200)
@given(st.sampled_from(State), st.sampled_from(State), facts_st,
       st.fixed_dictionaries({}, optional={"reason": st.text(max_size=3), "certificate_ref": st.text(max_size=3)}))
def test_property_never_escapes_graph(cur, to, facts, payload):
    if ok(cur, to, facts, payload):
        assert cur not in TERMINAL
        assert FORWARD.get(cur) == to or to in EXITS
        if to == State.SAMVAD:
            assert facts.heir_count >= 1 and facts.heirs_noticed == facts.heir_count
        if to == State.PACKET_READY:
            assert facts.heir_count >= 1 and facts.heirs_resolved == facts.heir_count
