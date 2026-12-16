"""Plain-JSON views of lifecycle state and the readable reason for each suspend.

Responsible for: the one wire shape of a case's lifecycle, with a human reason beside every code.
Must not: decide anything, or carry a figure of any kind.
"""
from typing import Any

from app.domain.lifecycle import Case
from app.domain.refusals import Refusal
from app.domain.suspends import SPEC_BY_KIND, SuspendKind

SUSPEND_REASONS: dict[SuspendKind, str] = {
    SuspendKind.AWAITING_DEATH_DATE: "A recorded death has no date yet, so no rule can be chosen.",
    SuspendKind.AWAITING_ROUTE: "No single rule could be chosen for a recorded death; see the route outcome.",
    SuspendKind.AWAITING_HEIR_GRAPH_FOR_DEATH: "A recorded death is not yet linked to its family tree.",
    SuspendKind.ALIVE_CLAIM_OPEN: "Someone says a person recorded as deceased is alive; that is not yet resolved.",
    SuspendKind.PARCEL_LINEAGE_OPEN: "The history of the land parcel (splits, merges, renumbering) is not settled.",
    SuspendKind.AWAITING_NOTICE_SERVICE: "Notice has not been served on every listed successor.",
    SuspendKind.OBJECTION_WINDOW_OPEN: "The period to object after notice has not ended.",
    SuspendKind.OBJECTION_UNDECIDED: "An objection has been filed and the authority has not decided it.",
    SuspendKind.OFFICE_RETURN_OPEN: "The office returned the file with reasons that are not yet answered.",
    SuspendKind.AWAITING_ORDER: "The file is submitted and no order has been recorded.",
    SuspendKind.APPEAL_PERIOD_RUNNING: "The appeal period after the order has not ended.",
    SuspendKind.PARTIAL_RECORDING_INCOMPLETE: "The office has not yet recorded every listed interest.",
    SuspendKind.ALIENATION_COURT_PERMISSION: "A sale or transfer involving a minor needs court permission on file.",
}


def refusal_json(r: Refusal) -> dict[str, Any]:
    """Stable code, readable reason, and the basis it rests on."""
    return {"code": r.code.value, "reason": r.reason, "rests_on": r.rests_on,
            "resolving_document": r.resolving_document, "detail": r.detail}


def suspends_json(case: Case) -> list[dict[str, Any]]:
    """Each open suspend with its reason and the actions it blocks."""
    return [
        {"code": k.value, "reason": SUSPEND_REASONS[k], "blocks": sorted(a.value for a in SPEC_BY_KIND[k].blocks)}
        for k in case.open_suspends
    ]
