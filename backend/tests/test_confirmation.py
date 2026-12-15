"""Competence rules for the six confirmation types, with a refusal test for each path."""
import uuid

import pytest

from app.domain.confirmation import (
    ClaimSubject,
    ConfirmationClaim,
    Confirmer,
    RefusalCode,
    decide,
)
from app.domain.confirmation import ConfirmationType as T

KN, MR, EN = "kn", "mr", "en"
SELF = uuid.UUID(int=1)
OTHER = uuid.UUID(int=2)


def claim(kind, subject=ClaimSubject.FACT, entered_by="enterer", **kw):
    return ConfirmationClaim(kind=kind, subject=subject, entered_by=entered_by, **kw)


def lay(**kw):
    return Confirmer(actor_id="family-member", **kw)


@pytest.mark.parametrize("kind", list(T))
def test_lay_interested_party_cannot_confirm_legal_characterisation(kind):
    d = decide(claim(kind, ClaimSubject.LEGAL_CHARACTERISATION), lay(has_direct_knowledge=True))
    assert not d.accepted
    assert d.code is RefusalCode.LEGAL_CHARACTERISATION_BY_LAY_INTERESTED_PARTY
    assert "ancestral" in d.reason


def test_professional_still_cannot_use_a_confirmation_type_for_legal_characterisation():
    d = decide(claim(T.PERSONAL_KNOWLEDGE, ClaimSubject.LEGAL_CHARACTERISATION),
               Confirmer(actor_id="adv", is_interested_party=False, is_legal_professional=True))
    assert d.code is RefusalCode.LEGAL_CHARACTERISATION_NOT_A_CONFIRMATION


def test_interested_legal_professional_is_not_treated_as_lay():
    d = decide(claim(T.PERSONAL_KNOWLEDGE, ClaimSubject.LEGAL_CHARACTERISATION),
               Confirmer(actor_id="adv", is_interested_party=True, is_legal_professional=True))
    assert d.code is RefusalCode.LEGAL_CHARACTERISATION_NOT_A_CONFIRMATION


def test_transcription():
    c = claim(T.TRANSCRIPTION, source_language=KN)
    assert decide(c, lay(languages_read=frozenset({KN}))).accepted
    d = decide(c, lay(languages_read=frozenset({EN})))
    assert d.code is RefusalCode.SOURCE_LANGUAGE_NOT_READ


def test_translation_needs_both_languages():
    c = claim(T.TRANSLATION, source_language=MR, target_language=EN)
    assert decide(c, lay(languages_read=frozenset({MR, EN}))).accepted
    assert decide(c, lay(languages_read=frozenset({MR}))).code is RefusalCode.LANGUAGE_PAIR_NOT_KNOWN


def test_personal_knowledge_requires_direct_knowledge():
    c = claim(T.PERSONAL_KNOWLEDGE)
    assert decide(c, lay(has_direct_knowledge=True)).accepted
    assert decide(c, lay()).code is RefusalCode.NO_DIRECT_KNOWLEDGE


def test_identity_requires_acquaintance_or_being_the_person():
    c = claim(T.IDENTITY, person_id=OTHER)
    assert decide(c, lay(acquainted_with=frozenset({OTHER}))).accepted
    assert decide(c, lay(person_id=OTHER)).accepted
    assert decide(c, lay()).code is RefusalCode.NOT_ACQUAINTED_WITH_PERSON
    assert decide(claim(T.IDENTITY), lay()).code is RefusalCode.NOT_ACQUAINTED_WITH_PERSON


def test_consent_only_by_person_or_representative():
    c = claim(T.CONSENT, person_id=SELF)
    assert decide(c, lay(person_id=SELF)).accepted
    assert decide(c, lay(person_id=OTHER, represents=frozenset({SELF}))).accepted
    assert decide(c, lay(person_id=OTHER)).code is RefusalCode.CONSENT_NOT_BY_THE_PERSON


def test_minor_cannot_consent_for_self_but_guardian_can():
    c = claim(T.CONSENT, person_id=SELF)
    assert decide(c, lay(person_id=SELF, is_minor=True)).code is RefusalCode.CONSENT_BY_MINOR
    assert decide(c, lay(person_id=OTHER, represents=frozenset({SELF}))).accepted


def test_receipt_only_by_recipient():
    c = claim(T.RECEIPT, person_id=SELF)
    assert decide(c, lay(person_id=SELF)).accepted
    assert decide(c, lay(person_id=OTHER)).code is RefusalCode.RECEIPT_NOT_BY_RECIPIENT


def test_father_death_date_is_confirmable_by_son_with_direct_knowledge():
    assert decide(claim(T.PERSONAL_KNOWLEDGE), lay(has_direct_knowledge=True)).accepted


def test_same_person_confirming_own_entry_is_not_corroboration():
    c = claim(T.PERSONAL_KNOWLEDGE, entered_by="family-member")
    d = decide(c, lay(has_direct_knowledge=True))
    assert d.accepted and not d.corroborating


def test_different_person_confirming_is_corroboration():
    d = decide(claim(T.PERSONAL_KNOWLEDGE, entered_by="someone-else"), lay(has_direct_knowledge=True))
    assert d.accepted and d.corroborating
