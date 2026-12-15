"""The gate in front of the one figure the product can produce.

Responsible for: enumerating every precondition for releasing a figure, and deciding, from typed facts,
which are unmet. Every precondition must be satisfied; a fact that is absent or unknown counts as unmet.
Must not: compute the figure, read the database, or let any single precondition be skipped.
"""

from dataclasses import dataclass, fields
from enum import StrEnum

from .refusals import CATALOGUE, RefusalCode


class Precondition(StrEnum):
    """Stable codes. Each is also a RefusalCode (GATE_*) in the single refusal catalogue, which owns the reason text."""

    JURISDICTION_RESOLVED = "GATE_JURISDICTION_RESOLVED"
    RULE_PACK_FULLY_CHECKED = "GATE_RULE_PACK_FULLY_CHECKED"
    RULE_PACK_SIGNED_OFF = "GATE_RULE_PACK_SIGNED_OFF"
    EVENT_DATE_FIXED = "GATE_EVENT_DATE_FIXED"
    NO_CONTESTED_DEPENDENCY = "GATE_NO_CONTESTED_DEPENDENCY"
    EVIDENCE_NOT_STALE = "GATE_EVIDENCE_NOT_STALE"
    PROOF_PATH_STRENGTH_MET = "GATE_PROOF_PATH_STRENGTH_MET"
    PARCEL_VERSION_UNAMBIGUOUS = "GATE_PARCEL_VERSION_UNAMBIGUOUS"
    NO_OPEN_SUSPEND_OR_REFUSAL = "GATE_NO_OPEN_SUSPEND_OR_REFUSAL"
    NOTICE_SERVED_NO_OBJECTION = "GATE_NOTICE_SERVED_NO_OBJECTION"
    CONFIRMATIONS_COMPETENT = "GATE_CONFIRMATIONS_COMPETENT"
    IDENTITY_LINKED = "GATE_IDENTITY_LINKED"
    ENGINE_RESULT_COMPUTED = "GATE_ENGINE_RESULT_COMPUTED"
    REQUESTER_AUTHORISED = "GATE_REQUESTER_AUTHORISED"


REASONS: dict[Precondition, str] = {p: CATALOGUE[RefusalCode(p.value)].reason for p in Precondition}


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
    unmet = tuple(Unmet(p, REASONS[p]) for p in Precondition if by_name[p.name.lower()] is not True)
    return GateResult(unmet=unmet)
