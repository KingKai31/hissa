"""The gate in front of the one figure the product can produce.

Responsible for: enumerating every precondition for releasing a figure, and deciding, from typed facts,
which are unmet. Every precondition must be satisfied; a fact that is absent or unknown counts as unmet.
Must not: compute the figure, read the database, or let any single precondition be skipped.
"""
from dataclasses import dataclass, fields
from enum import StrEnum


class Precondition(StrEnum):
    """Stable codes. Each maps to one named reason; Stream C's refusal catalogue adopts them by code."""

    JURISDICTION_RESOLVED = "gate_jurisdiction_resolved"
    RULE_PACK_FULLY_CHECKED = "gate_rule_pack_fully_checked"
    RULE_PACK_SIGNED_OFF = "gate_rule_pack_signed_off"
    EVENT_DATE_FIXED = "gate_event_date_fixed"
    NO_CONTESTED_DEPENDENCY = "gate_no_contested_dependency"
    EVIDENCE_NOT_STALE = "gate_evidence_not_stale"
    PROOF_PATH_STRENGTH_MET = "gate_proof_path_strength_met"
    PARCEL_VERSION_UNAMBIGUOUS = "gate_parcel_version_unambiguous"
    NO_OPEN_SUSPEND_OR_REFUSAL = "gate_no_open_suspend_or_refusal"
    NOTICE_SERVED_NO_OBJECTION = "gate_notice_served_no_objection"
    CONFIRMATIONS_COMPETENT = "gate_confirmations_competent"
    IDENTITY_LINKED = "gate_identity_linked"
    ENGINE_RESULT_COMPUTED = "gate_engine_result_computed"
    REQUESTER_AUTHORISED = "gate_requester_authorised"


REASONS: dict[Precondition, str] = {
    Precondition.JURISDICTION_RESOLVED: "The law for this land and event is not settled to exactly one rule set.",
    Precondition.RULE_PACK_FULLY_CHECKED: "The rule set for this place is not in the fully checked register.",
    Precondition.RULE_PACK_SIGNED_OFF: "The rule set has not been signed off by an advocate.",
    Precondition.EVENT_DATE_FIXED: "The date of the event is missing or falls across a change in the law.",
    Precondition.NO_CONTESTED_DEPENDENCY: "A fact this rests on is contested.",
    Precondition.EVIDENCE_NOT_STALE: "Evidence this rests on has changed since it was last assessed.",
    Precondition.PROOF_PATH_STRENGTH_MET: "A chain of evidence behind this is too weak.",
    Precondition.PARCEL_VERSION_UNAMBIGUOUS: "It is not settled which version of the parcel this concerns.",
    Precondition.NO_OPEN_SUSPEND_OR_REFUSAL: "The case is paused or refused on a named condition.",
    Precondition.NOTICE_SERVED_NO_OBJECTION: "Notice is not shown as served, or an objection is open.",
    Precondition.CONFIRMATIONS_COMPETENT: "A needed confirmation is missing, or its giver is not competent to give it.",
    Precondition.IDENTITY_LINKED: "A person is not linked to their records.",
    Precondition.ENGINE_RESULT_COMPUTED: "The rules cannot reach a result without assumptions.",
    Precondition.REQUESTER_AUTHORISED: "The requester is not authorised to ask for this figure.",
}


@dataclass(frozen=True)
class GateFacts:
    """One field per precondition. None means unknown, and unknown is unmet."""

    jurisdiction_resolved: bool | None = None
    rule_pack_fully_checked: bool | None = None
    rule_pack_signed_off: bool | None = None
    event_date_fixed: bool | None = None
    no_contested_dependency: bool | None = None
    evidence_not_stale: bool | None = None
    proof_path_strength_met: bool | None = None
    parcel_version_unambiguous: bool | None = None
    no_open_suspend_or_refusal: bool | None = None
    notice_served_no_objection: bool | None = None
    confirmations_competent: bool | None = None
    identity_linked: bool | None = None
    engine_result_computed: bool | None = None
    requester_authorised: bool | None = None


@dataclass(frozen=True)
class Unmet:
    """A precondition that did not hold, with its code and reason."""

    code: Precondition
    reason: str


@dataclass(frozen=True)
class GateResult:
    """Open only when nothing is unmet."""

    unmet: tuple[Unmet, ...]

    @property
    def open(self) -> bool:
        return not self.unmet


def evaluate(facts: GateFacts) -> GateResult:
    """Return every unmet precondition. Exactly True satisfies one; anything else does not."""
    by_name = {f.name: getattr(facts, f.name) for f in fields(facts)}
    unmet = tuple(
        Unmet(p, REASONS[p]) for p in Precondition if by_name[p.value.removeprefix("gate_")] is not True
    )
    return GateResult(unmet=unmet)
