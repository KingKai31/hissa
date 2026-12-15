"""Belnap four-valued epistemic state.

Responsible for: the four states and the single combining operation, join, over the
information order (UNKNOWN below SUPPORTED and CONTRADICTED, both below CONTESTED).
Must not: offer any operation that maps CONTESTED to another state, rank states
as better or worse, or import any other layer.
"""
from collections.abc import Iterable
from enum import StrEnum

from app.domain.evidence import Stance


class EpistemicState(StrEnum):
    """Exactly one holds for every proposition."""

    UNKNOWN = "unknown"
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    CONTESTED = "contested"


def join(a: EpistemicState, b: EpistemicState) -> EpistemicState:
    """Combine two bodies of evidence about one proposition. Commutative, associative,
    idempotent; UNKNOWN is the identity and CONTESTED absorbs everything."""
    if a == b:
        return a
    if a == EpistemicState.UNKNOWN:
        return b
    if b == EpistemicState.UNKNOWN:
        return a
    return EpistemicState.CONTESTED


def state_from_stances(stances: Iterable[Stance]) -> EpistemicState:
    """State implied by a set of evidence links: for, against, both or neither."""
    state = EpistemicState.UNKNOWN
    for stance in stances:
        state = join(state, STANCE_STATE[stance])
    return state


STANCE_STATE: dict[Stance, EpistemicState] = {
    Stance.SUPPORTS: EpistemicState.SUPPORTED,
    Stance.CONTRADICTS: EpistemicState.CONTRADICTED,
}


class Standing(StrEnum):
    """What a reader is told about a node in the causal graph: the four Belnap values plus
    RESTS_ON_CONTRADICTED, for a node with no evidence against it that depends on a
    CONTRADICTED premise. It is derived, never stored, and never joined."""

    UNKNOWN = "unknown"
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    CONTESTED = "contested"
    RESTS_ON_CONTRADICTED = "rests_on_contradicted"
