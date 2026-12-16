"""Confirmation types and the competence rule for each.

Responsible for: deciding whether a given person may give a given confirmation, and whether
that confirmation is independent of whoever entered the value.
Must not: persist anything, read the clock, or decide a legal characterisation itself.

Legal characterisation (ancestral, governing Act, heir-set completeness) is deliberately not
one of the six confirmation types: no lay interested party can confirm it (master record 3.10).
"""
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class ConfirmationType(StrEnum):
    """The six things a person can be asked to confirm."""

    TRANSCRIPTION = "transcription"
    TRANSLATION = "translation"
    PERSONAL_KNOWLEDGE = "personal_knowledge"
    IDENTITY = "identity"
    CONSENT = "consent"
    RECEIPT = "receipt"


class ClaimSubject(StrEnum):
    """What the claim being confirmed is about."""

    FACT = "fact"
    LEGAL_CHARACTERISATION = "legal_characterisation"


class RefusalCode(StrEnum):
    """Stable reasons a confirmation is refused."""

    LEGAL_CHARACTERISATION_BY_LAY_INTERESTED_PARTY = "legal_characterisation_by_lay_interested_party"
    LEGAL_CHARACTERISATION_NOT_A_CONFIRMATION = "legal_characterisation_not_a_confirmation"
    SOURCE_LANGUAGE_NOT_READ = "source_language_not_read"
    LANGUAGE_PAIR_NOT_KNOWN = "language_pair_not_known"
    NO_DIRECT_KNOWLEDGE = "no_direct_knowledge"
    NOT_ACQUAINTED_WITH_PERSON = "not_acquainted_with_person"
    CONSENT_NOT_BY_THE_PERSON = "consent_not_by_the_person"
    CONSENT_BY_MINOR = "consent_by_minor"
    RECEIPT_NOT_BY_RECIPIENT = "receipt_not_by_recipient"


@dataclass(frozen=True)
class Confirmer:
    """The person giving a confirmation, described by competence, not by title."""

    actor_id: str
    person_id: UUID | None = None
    is_interested_party: bool = True
    is_legal_professional: bool = False
    languages_read: frozenset[str] = frozenset()
    has_direct_knowledge: bool = False
    acquainted_with: frozenset[UUID] = frozenset()
    represents: frozenset[UUID] = frozenset()
    is_minor: bool = False


@dataclass(frozen=True)
class ConfirmationClaim:
    """What is being confirmed. person_id is the person the claim concerns (consenter,
    recipient, or the person an identity claim is about)."""

    kind: ConfirmationType
    subject: ClaimSubject
    entered_by: str
    person_id: UUID | None = None
    source_language: str | None = None
    target_language: str | None = None


@dataclass(frozen=True)
class ConfirmationDecision:
    """Outcome. corroborating is False when the confirmer is the person who entered the value:
    agreement between one person's two entries carries no information."""

    accepted: bool
    corroborating: bool = False
    code: RefusalCode | None = None
    reason: str = ""


def _refuse(code: RefusalCode, reason: str) -> ConfirmationDecision:
    return ConfirmationDecision(accepted=False, code=code, reason=reason)


def _is_lay_interested(c: Confirmer) -> bool:
    return c.is_interested_party and not c.is_legal_professional


def _competence_refusal(claim: ConfirmationClaim, c: Confirmer) -> ConfirmationDecision | None:
    """Return a refusal if c is not competent to give this confirmation, else None."""
    if claim.subject is ClaimSubject.LEGAL_CHARACTERISATION:
        if _is_lay_interested(c):
            return _refuse(
                RefusalCode.LEGAL_CHARACTERISATION_BY_LAY_INTERESTED_PARTY,
                "A family member cannot confirm a legal characterisation such as ancestral "
                "property, the governing Act, or a complete set of family members.",
            )
        return _refuse(
            RefusalCode.LEGAL_CHARACTERISATION_NOT_A_CONFIRMATION,
            "Legal characterisation is not one of the six confirmation types; it needs a "
            "separate professional determination.",
        )
    kind = claim.kind
    if kind is ConfirmationType.TRANSCRIPTION:
        if claim.source_language not in c.languages_read:
            return _refuse(RefusalCode.SOURCE_LANGUAGE_NOT_READ, "Confirmer cannot read the source script.")
    elif kind is ConfirmationType.TRANSLATION:
        if not {claim.source_language, claim.target_language} <= c.languages_read:
            return _refuse(RefusalCode.LANGUAGE_PAIR_NOT_KNOWN, "Confirmer does not know both languages.")
    elif kind is ConfirmationType.PERSONAL_KNOWLEDGE:
        if not c.has_direct_knowledge:
            return _refuse(RefusalCode.NO_DIRECT_KNOWLEDGE, "Confirmer did not witness the fact.")
    elif kind is ConfirmationType.IDENTITY:
        if claim.person_id is None or (
            claim.person_id != c.person_id and claim.person_id not in c.acquainted_with
        ):
            return _refuse(RefusalCode.NOT_ACQUAINTED_WITH_PERSON, "Confirmer does not know this person.")
    elif kind is ConfirmationType.CONSENT:
        if claim.person_id is None or (claim.person_id != c.person_id and claim.person_id not in c.represents):
            return _refuse(
                RefusalCode.CONSENT_NOT_BY_THE_PERSON,
                "Only the person or their authorised representative can consent.",
            )
        if c.is_minor and claim.person_id == c.person_id:
            return _refuse(RefusalCode.CONSENT_BY_MINOR, "A minor cannot consent for themself.")
    elif kind is ConfirmationType.RECEIPT and (claim.person_id is None or claim.person_id != c.person_id):
        return _refuse(RefusalCode.RECEIPT_NOT_BY_RECIPIENT, "Only the recipient can confirm receipt.")
    return None


def decide(claim: ConfirmationClaim, confirmer: Confirmer) -> ConfirmationDecision:
    """Apply the competence rule for claim.kind to confirmer."""
    refusal = _competence_refusal(claim, confirmer)
    if refusal is not None:
        return refusal
    return ConfirmationDecision(accepted=True, corroborating=confirmer.actor_id != claim.entered_by)
