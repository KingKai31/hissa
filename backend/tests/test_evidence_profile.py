"""Evidence profile: partial order, incomparability, meet, and absence of a tier concept."""
import re
from dataclasses import fields, replace
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.domain.evidence_profile import (
    SOURCE_CLASS_DOMINANCE,
    AdministrativeStatus,
    Authenticity,
    ContradictionLevel,
    Directness,
    EvidenceProfile,
    IdentityLinkage,
    LegalStatus,
    Ordering,
    Question,
    SourceClass,
    TemporalCoverage,
    compare,
    maximal,
    meet,
)

BASE = EvidenceProfile(
    source_class=SourceClass.REGISTERED_INSTRUMENT,
    authenticity=Authenticity.ISSUER_MATCHED,
    directness=Directness.PRIMARY,
    temporal_coverage=TemporalCoverage.FULL,
    identity_linkage=IdentityLinkage.IDENTIFIER_LINKED,
    corroboration=1,
    contradiction=ContradictionLevel.UNOPPOSED,
    administrative_status=AdministrativeStatus.CURRENT,
    legal_status=LegalStatus.UNTESTED,
)
INSTRUMENT = BASE
FISCAL_REGISTER = replace(BASE, source_class=SourceClass.FISCAL_REGISTER)

profiles = st.builds(
    EvidenceProfile,
    source_class=st.sampled_from(SourceClass),
    authenticity=st.sampled_from(Authenticity),
    directness=st.sampled_from(Directness),
    temporal_coverage=st.sampled_from(TemporalCoverage),
    identity_linkage=st.sampled_from(IdentityLinkage),
    corroboration=st.integers(0, 3),
    contradiction=st.sampled_from(ContradictionLevel),
    administrative_status=st.sampled_from(AdministrativeStatus),
    legal_status=st.sampled_from(LegalStatus),
)
questions = st.sampled_from(Question)


def test_fiscal_register_and_registered_instrument_incomparable_on_title() -> None:
    assert compare(FISCAL_REGISTER, INSTRUMENT, Question.TITLE) is Ordering.INCOMPARABLE
    assert compare(INSTRUMENT, FISCAL_REGISTER, Question.TITLE) is Ordering.INCOMPARABLE


def test_registered_instrument_does_not_dominate_fiscal_register_on_possession() -> None:
    assert compare(INSTRUMENT, FISCAL_REGISTER, Question.POSSESSION) is Ordering.INCOMPARABLE
    assert compare(FISCAL_REGISTER, INSTRUMENT, Question.POSSESSION) is Ordering.INCOMPARABLE


def test_comparison_can_still_pick_a_winner_where_one_exists() -> None:
    oral = replace(BASE, source_class=SourceClass.ORAL_STATEMENT)
    assert compare(INSTRUMENT, oral, Question.TITLE) is Ordering.GREATER
    assert compare(oral, INSTRUMENT, Question.TITLE) is Ordering.LESS
    assert compare(INSTRUMENT, INSTRUMENT, Question.TITLE) is Ordering.EQUAL
    unchecked = replace(INSTRUMENT, authenticity=Authenticity.UNCHECKED)
    assert compare(INSTRUMENT, unchecked, Question.TITLE) is Ordering.GREATER


def test_better_on_one_dimension_worse_on_another_is_incomparable() -> None:
    a = replace(BASE, authenticity=Authenticity.UNCHECKED, directness=Directness.PRIMARY)
    b = replace(BASE, authenticity=Authenticity.ISSUER_MATCHED, directness=Directness.HEARSAY)
    assert compare(a, b, Question.TITLE) is Ordering.INCOMPARABLE


def test_maximal_keeps_incomparable_profiles_and_drops_dominated() -> None:
    weak = replace(INSTRUMENT, authenticity=Authenticity.UNCHECKED)
    kept = maximal([INSTRUMENT, FISCAL_REGISTER, weak], Question.TITLE)
    assert INSTRUMENT in kept and FISCAL_REGISTER in kept and weak not in kept


def test_negative_corroboration_refused() -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        replace(BASE, corroboration=-1)


def test_exactly_nine_dimensions_and_no_aggregate_field() -> None:
    names = [f.name for f in fields(EvidenceProfile)]
    assert names == [
        "source_class", "authenticity", "directness", "temporal_coverage", "identity_linkage",
        "corroboration", "contradiction", "administrative_status", "legal_status",
    ]


_VERIFICATION_BAR = re.compile(r"\btier[ _][ab](?![A-Za-z0-9])", re.IGNORECASE)
_EVIDENCE_TIER = re.compile(r"tier|ladder", re.IGNORECASE)


def has_evidence_tier_concept(text: str) -> bool:
    """True if text mentions the deleted evidence ladder; the Tier A/B verification bar is not that concept."""
    return bool(_EVIDENCE_TIER.search(_VERIFICATION_BAR.sub("", text)))


def test_no_tier_concept_in_application_code() -> None:
    app_dir = Path(__file__).resolve().parents[1] / "app"
    hits = [str(p) for p in app_dir.rglob("*.py") if has_evidence_tier_concept(p.read_text(encoding="utf-8"))]
    assert hits == []


def test_tier_scan_flags_evidence_tier_but_not_verification_bar() -> None:
    assert has_evidence_tier_concept("evidence tier 3")
    assert has_evidence_tier_concept("the ladder")
    assert has_evidence_tier_concept("Tier A and evidence tier 3")
    assert not has_evidence_tier_concept("Tier A record")
    assert not has_evidence_tier_concept("TIER B, tier_a, tier_b, tier_a_records.jsonl")
    assert has_evidence_tier_concept("tier_apex")


@pytest.mark.parametrize("question", list(Question))
def test_source_class_dominance_is_a_strict_partial_order(question: Question) -> None:
    pairs = SOURCE_CLASS_DOMINANCE[question]
    assert all((b, a) not in pairs and a != b for a, b in pairs)
    assert all((a, d) in pairs for a, b in pairs for c, d in pairs if b == c)


@given(profiles, questions)
def test_reflexive(a: EvidenceProfile, q: Question) -> None:
    assert compare(a, a, q) is Ordering.EQUAL


@given(profiles, profiles, questions)
def test_antisymmetric_swap(a: EvidenceProfile, b: EvidenceProfile, q: Question) -> None:
    flip = {
        Ordering.GREATER: Ordering.LESS, Ordering.LESS: Ordering.GREATER,
        Ordering.EQUAL: Ordering.EQUAL, Ordering.INCOMPARABLE: Ordering.INCOMPARABLE,
    }
    assert compare(b, a, q) is flip[compare(a, b, q)]


@given(profiles, profiles, profiles, questions)
def test_greater_is_transitive(a: EvidenceProfile, b: EvidenceProfile, c: EvidenceProfile, q: Question) -> None:
    if compare(a, b, q) is Ordering.GREATER and compare(b, c, q) is Ordering.GREATER:
        assert compare(a, c, q) is Ordering.GREATER


@given(profiles, profiles, questions)
def test_meet_is_a_lower_bound_and_commutative(a: EvidenceProfile, b: EvidenceProfile, q: Question) -> None:
    m = meet(a, b)
    assert m == meet(b, a)
    assert compare(m, a, q) in (Ordering.LESS, Ordering.EQUAL)
    assert compare(m, b, q) in (Ordering.LESS, Ordering.EQUAL)
