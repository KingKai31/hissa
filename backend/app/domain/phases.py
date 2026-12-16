"""Lifecycle vocabulary: phases, terminal exits and the actions a suspend can block.

Responsible for: names and ordering only.
Must not: hold transition logic or any suspend predicate.
"""

from enum import StrEnum


class Phase(StrEnum):
    """Where a case is. The last four are terminal."""

    INTAKE = "intake"
    HEIR_GRAPH = "heir_graph"
    NOTICE = "notice"
    PACKET_READY = "packet_ready"
    SUBMITTED = "submitted"
    ORDER_RECORDED = "order_recorded"
    COMPLETED = "completed"
    WITHDRAWN = "withdrawn"
    REFUSED = "refused"
    REFERRED = "referred"


# Kept terminal exits, and why each is genuinely terminal:
# COMPLETED: order final, appeal period over, every heir recorded; nothing left to wait for.
# WITHDRAWN: the claimant's own irrevocable choice; waiting cannot change it (a new case is opened).
# REFUSED: permanently outside scope by law (e.g. Scheduled Tribe area); no fact in the file can change it.
# REFERRED: handed to legal aid or a court; the product has no further role in the case.
TERMINAL = frozenset({Phase.COMPLETED, Phase.WITHDRAWN, Phase.REFUSED, Phase.REFERRED})

FORWARD: dict[Phase, Phase] = {
    Phase.INTAKE: Phase.HEIR_GRAPH,
    Phase.HEIR_GRAPH: Phase.NOTICE,
    Phase.NOTICE: Phase.PACKET_READY,
    Phase.PACKET_READY: Phase.SUBMITTED,
    Phase.SUBMITTED: Phase.ORDER_RECORDED,
    Phase.ORDER_RECORDED: Phase.COMPLETED,
}
ORDER: tuple[Phase, ...] = (
    Phase.INTAKE,
    Phase.HEIR_GRAPH,
    Phase.NOTICE,
    Phase.PACKET_READY,
    Phase.SUBMITTED,
    Phase.ORDER_RECORDED,
    Phase.COMPLETED,
)


def reached(phase: Phase, at_least: Phase) -> bool:
    """True when phase is at or beyond at_least on the forward path."""
    return phase in ORDER and ORDER.index(phase) >= ORDER.index(at_least)


class Action(StrEnum):
    """What a suspend can block. Scoping suspends to actions is what keeps a pause narrow."""

    ADVANCE = "advance"
    BUILD_PACK = "build_pack"
    SUBMIT = "submit"
    COMPLETE = "complete"
    ALIENATE = "alienate"


ACTION_FOR_TARGET: dict[Phase, Action] = {
    Phase.PACKET_READY: Action.BUILD_PACK,
    Phase.SUBMITTED: Action.SUBMIT,
    Phase.COMPLETED: Action.COMPLETE,
}
