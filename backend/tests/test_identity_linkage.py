"""Identity linkage is graded evidence across scripts, never a boolean."""
import uuid

from app.domain.identity import (
    LinkageEvidence,
    LinkageProfile,
    LinkStrength,
    PersonRecord,
    grade_linkage,
    skeleton,
)


def rec(name, *attrs, i=1):
    return PersonRecord(id=uuid.UUID(int=i), name=name, attributes=tuple(attrs))


def test_transliterations_share_a_skeleton_across_scripts():
    group = ["Siddappa", "Siddapa", "ಸಿದ್ದಪ್ಪ", "सिद्धाप्पा"]
    assert len({skeleton(n) for n in group}) == 1
    assert skeleton("Ramesh") == skeleton("रमेश") == skeleton("ರಮೇಶ")
    assert skeleton("Ramesh") != skeleton("Suresh")


def test_exact_name_alone_is_only_weak_or_moderate_not_strong():
    p = grade_linkage(LinkageEvidence(rec("Ramesh"), rec("Ramesh", i=2)))
    assert p.strength is LinkStrength.WEAK


def test_variant_name_is_weaker_than_exact():
    exact = grade_linkage(LinkageEvidence(rec("Ramesh"), rec("Ramesh", i=2)))
    variant = grade_linkage(LinkageEvidence(rec("Ramesh"), rec("ರಮೇಶ", i=2)))
    assert variant.name < exact.name


def test_name_plus_attributes_plus_attestation_is_strong():
    attrs = (("father", "Siddappa"), ("village", "Hubballi"))
    ev = LinkageEvidence(rec("Ramesh", *attrs), rec("Ramesh", *attrs, i=2), independent_identity_confirmations=2)
    assert grade_linkage(ev).strength is LinkStrength.STRONG


def test_relationship_descriptor_alone_is_weak():
    ev = LinkageEvidence(rec("Ramesh"), rec("eldest son of Siddappa", i=2), descriptor_resolves_to_other=True)
    assert grade_linkage(ev).strength is LinkStrength.WEAK


def test_same_name_borne_by_two_family_members_caps_linkage():
    ev = LinkageEvidence(rec("Ramesh"), rec("Ramesh", i=2), independent_identity_confirmations=0, homonyms_in_family=1)
    p = grade_linkage(ev)
    assert p.homonym_ambiguity and p.strength is LinkStrength.WEAK


def test_homonym_resolved_by_attestation():
    ev = LinkageEvidence(rec("Ramesh"), rec("Ramesh", i=2), independent_identity_confirmations=1, homonyms_in_family=1)
    assert grade_linkage(ev).strength is LinkStrength.MODERATE


def test_conflicting_attribute_gives_conflicted():
    ev = LinkageEvidence(rec("Ramesh", ("dob", "1950")), rec("Ramesh", ("dob", "1962"), i=2),
                         independent_identity_confirmations=2)
    p = grade_linkage(ev)
    assert p.strength is LinkStrength.CONFLICTED and p.conflicting_attributes == ("dob",)


def test_unrelated_names_give_none():
    assert grade_linkage(LinkageEvidence(rec("Ramesh"), rec("Suresh", i=2))).strength is LinkStrength.NONE


def test_result_is_a_profile_not_a_boolean():
    p = grade_linkage(LinkageEvidence(rec("Ramesh"), rec("Ramesh", i=2)))
    assert isinstance(p, LinkageProfile) and not isinstance(p, bool)
    assert not hasattr(p, "is_same_person")


def test_integrity_chain_wording_does_not_claim_tamper_proof():
    from app.main import EventOut
    from app.models import Event

    for field in ("prev_hash", "hash"):
        desc = EventOut.model_fields[field].description or ""
        assert "not proof" in desc
    assert "tamper-proof" not in (Event.__doc__ or "").lower()
    assert "does not show that any event was true" in (Event.__doc__ or "")
