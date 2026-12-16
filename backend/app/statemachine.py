"""Legacy pure case state machine. No DB, no I/O.

Deprecated: replaced by app.domain.lifecycle (scoped suspends). Cutover of the
cases.state column and every service that reads it is tracked in issue #26.
Do not import this module from new code; ci/check_statemachine_imports.py enforces it.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional


class State(str, Enum):
    DRAFT = "DRAFT"
    INTAKE = "INTAKE"
    HEIR_GRAPH = "HEIR_GRAPH"
    REACH = "REACH"
    SAMVAD = "SAMVAD"
    PACKET_READY = "PACKET_READY"
    HANDED_OVER = "HANDED_OVER"
    NOTICE_PERIOD = "NOTICE_PERIOD"
    CERTIFIED = "CERTIFIED"
    ROUTED_FREE_CAMP = "ROUTED_FREE_CAMP"
    ROUTED_DLSA = "ROUTED_DLSA"
    ABANDONED = "ABANDONED"


S = State
FORWARD: dict[State, State] = {
    S.DRAFT: S.INTAKE,
    S.INTAKE: S.HEIR_GRAPH,
    S.HEIR_GRAPH: S.REACH,
    S.REACH: S.SAMVAD,
    S.SAMVAD: S.PACKET_READY,
    S.PACKET_READY: S.HANDED_OVER,
    S.HANDED_OVER: S.NOTICE_PERIOD,
    S.NOTICE_PERIOD: S.CERTIFIED,
}
EXITS = frozenset({S.ROUTED_FREE_CAMP, S.ROUTED_DLSA, S.ABANDONED})
TERMINAL = frozenset({S.CERTIFIED}) | EXITS


class TransitionError(Exception):
    code = "transition_error"


class InvalidTransition(TransitionError):
    code = "invalid_transition"


class GuardFailed(TransitionError):
    code = "guard_failed"


@dataclass(frozen=True)
class Facts:
    """Snapshot of case data the guards need (built by the service layer)."""

    has_parcel: bool = False
    document_count: int = 0
    heir_count: int = 0
    consent_total: int = 0
    # heirs whose consent is 'granted' or the explicit 'undetermined' route
    heirs_resolved: int = 0
    has_packet: bool = False
    # heirs with at least one notice record
    heirs_noticed: int = 0


Guard = Callable[[Facts, dict], Optional[str]]


def _need(cond: bool, msg: str) -> Optional[str]:
    return None if cond else msg


GUARDS: dict[tuple[State, State], Guard] = {
    (S.DRAFT, S.INTAKE): lambda f, p: _need(f.has_parcel, "parcel required"),
    (S.INTAKE, S.HEIR_GRAPH): lambda f, p: _need(f.document_count >= 1, "at least one document required"),
    (S.HEIR_GRAPH, S.REACH): lambda f, p: _need(f.heir_count >= 1, "at least one family member required"),
    (S.REACH, S.SAMVAD): lambda f, p: _need(
        f.heir_count >= 1 and f.heirs_noticed == f.heir_count, "every family member needs a notice record"
    ),
    (S.SAMVAD, S.PACKET_READY): lambda f, p: _need(
        f.heir_count >= 1 and f.heirs_resolved == f.heir_count,
        "every family member needs a granted consent or an explicit 'undetermined' route",
    ),
    (S.PACKET_READY, S.HANDED_OVER): lambda f, p: _need(f.has_packet, "packet required"),
    (S.HANDED_OVER, S.NOTICE_PERIOD): lambda f, p: None,
    (S.NOTICE_PERIOD, S.CERTIFIED): lambda f, p: _need(
        isinstance(p.get("certificate_ref"), str) and 0 < len(p["certificate_ref"].strip()) <= 200,
        "payload.certificate_ref required",
    ),
}
EXIT_GUARD: Guard = lambda f, p: _need(
    isinstance(p.get("reason"), str) and p["reason"].strip() != "", "payload.reason required"
)


def check_transition(cur: State, to: State, facts: Facts, payload: Optional[dict] = None) -> None:
    payload = payload or {}
    if cur in TERMINAL:
        raise InvalidTransition(f"{cur.value} is terminal")
    if to in EXITS:
        guard = EXIT_GUARD
    elif FORWARD.get(cur) == to:
        guard = GUARDS[(cur, to)]
    else:
        raise InvalidTransition(f"{cur.value} -> {to.value} not allowed")
    err = guard(facts, payload)
    if err:
        raise GuardFailed(err)
