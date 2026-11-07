from datetime import date

import pytest
from conftest import member
from hissa_case.generator import generate_case
from hissa_case.models import MutationEntry
from hissa_case.names import match
from hissa_case.stall import Route, classify, triage
from hissa_rules.models import State


def names(ci):
    return [c.code for c in classify(ci)]


def test_clean_has_no_codes(base, base_ka):
    assert names(base) == [] and names(base_ka) == []


def test_every_code_has_rule_and_evidence():
    ci = generate_case(9, State.KA, ("migrant", "unlisted_daughter", "objection", "name_mismatch", "multigen",
                                     "tenure", "pacs")).input
    cs = classify(ci)
    assert len(cs) == 7
    assert all(c.rule_id.startswith("STALL-") and c.evidence for c in cs)


# --- migrant_heir
def test_migrant_fires(base):
    member(base, "S1").migrated = True
    assert names(base) == ["migrant_heir"]


def test_migrant_dead_does_not_fire(base):
    m = member(base, "S1")
    m.migrated, m.alive, m.death_date = True, False, date(2001, 1, 1)
    assert "migrant_heir" not in names(base)


# --- daughter_not_listed
def test_daughter_not_listed_fires(base):
    d = member(base, "Dg1")
    base.record.listed_heirs = [h for h in base.record.listed_heirs if h != d.name]
    assert "daughter_not_listed" in names(base)


def test_daughter_listed_under_native_script_does_not_fire(base):
    ci = generate_case(1, State.MH, (), "latin", record_script="native").input
    assert "daughter_not_listed" not in names(ci)


def test_daughter_in_record_owner_counts_as_listed(base):
    d = member(base, "Dg1")
    base.record.listed_heirs = [h for h in base.record.listed_heirs if h != d.name]
    base.record.owners.append(d.name)
    assert "daughter_not_listed" not in names(base)


def test_unlisted_son_is_not_daughter_code(base):
    s = member(base, "S1")
    base.record.listed_heirs = [h for h in base.record.listed_heirs if h != s.name]
    assert "daughter_not_listed" not in names(base)


# --- objection_risk
@pytest.mark.parametrize("field", ["objection_filed", "dispute", "will_exists", "prior_release"])
def test_objection_fires(base, field):
    setattr(base.record, field, True)
    assert "objection_risk" in names(base)


def test_objection_mutation_fires(base):
    base.record.mutations.append(MutationEntry(kind="caveat", note="caveat by cousin"))
    assert "objection_risk" in names(base)


def test_plain_mutations_do_not_fire(base):
    base.record.mutations.append(MutationEntry(kind="sale", to_name="Someone"))
    assert "objection_risk" not in names(base)


# --- name_mismatch
def test_name_mismatch_father_name_dropped():
    ci = generate_case(4, State.MH, ("name_mismatch",), "latin", "latin").input
    assert names(ci) == ["name_mismatch"]


def test_name_mismatch_absent_owner(base):
    base.record.owners = ["Totally Different"]
    base.record.mutations = []
    assert "name_mismatch" in names(base)


def test_same_name_across_scripts_and_initials_do_not_fire():
    assert "name_mismatch" not in names(generate_case(1, State.MH, (), "latin", "native").input)
    assert "name_mismatch" not in names(generate_case(1, State.KA, (), "native", "latin").input)
    for st in (State.MH, State.KA):
        ci = generate_case(3, st, ("initials",), "latin").input
        assert "." in ci.record.owners[0]  # initials form on the record
        assert names(ci) == []


def test_heir_variant_spelling_fires(base):
    m = member(base, "S1")
    i = base.record.listed_heirs.index(m.name)
    base.record.listed_heirs[i] = m.name.split()[0] + " " + m.name.split()[-1]  # drops father's name
    assert "name_mismatch" in names(base)


def test_vowel_only_variation_is_same():
    assert match("Deshmukh", "Deshmuk").same
    assert match("Patil", "Patel").same
    assert not match("Ramesh Patil", "Suresh Patil").likely


# --- multi_generation
def test_multigen_predeceased_branch_fires():
    ci = generate_case(6, State.MH, ("multigen",), "latin").input
    assert names(ci) == ["multi_generation"]


def test_multigen_heir_died_after_owner(base):
    m = member(base, "S1")
    m.alive, m.death_date = False, date(base.family.deceased.death_date.year + 1, 1, 1)
    assert "multi_generation" in names(base)


def test_multigen_record_in_dead_ancestor_name(base):
    from hissa_case.models import Member
    from hissa_rules.models import Gender
    base.family.members.append(Member(id="F", name="Dnyandev Patil", relation="father", gender=Gender.M,
                                      alive=False, death_date=date(1990, 1, 1)))
    base.record.owners, base.record.mutations = ["Dnyandev Patil"], []
    assert "multi_generation" in names(base)


def test_multigen_dead_parent_alone_does_not_fire(base):
    from hissa_case.models import Member
    from hissa_rules.models import Gender
    base.family.members.append(Member(id="F", name="Dnyandev Patil", relation="father", gender=Gender.M,
                                      alive=False, death_date=date(1990, 1, 1)))
    assert "multi_generation" not in names(base)


def test_childless_predeceased_son_does_not_fire(base):
    m = member(base, "S1")
    m.alive, m.death_date = False, date(2001, 1, 1)
    assert "multi_generation" not in names(base)


# --- tenure / pacs
def test_tenure(base):
    assert "tenure_flag" not in names(base)
    base.record.tenure_restricted, base.record.tenure_note = True, "new tenure"
    assert names(base) == ["tenure_flag"]


def test_pacs(base):
    assert "pacs_dues_nominee" not in names(base)
    base.record.pacs_dues = True
    assert names(base) == ["pacs_dues_nominee"]
    base.record.pacs_dues, base.record.pacs_nominee = False, "Someone"
    assert names(base) == ["pacs_dues_nominee"]


# --- routing
def test_route_free_camp(base, base_ka):
    for ci in (base, base_ka):
        t = triage(ci)
        assert t.route == Route.FREE_CAMP and t.rules_status == "COMPUTED" and not t.codes


def test_route_hissa_case_for_codes(base):
    member(base, "S1").migrated = True
    assert triage(base).route == Route.HISSA_CASE


def test_route_dlsa_on_dispute(base):
    base.record.dispute = True
    t = triage(base)
    assert t.route == Route.DLSA and "dispute" in t.reasons[0]


@pytest.mark.parametrize("field", ["will_exists", "tenure_restricted"])
def test_route_dlsa_when_rules_undetermined(base, field):
    setattr(base.record, field, True)
    t = triage(base)
    assert t.route == Route.DLSA and t.rules_status == "UNDETERMINED"


def test_route_hissa_case_on_graph_issue(base):
    base.family.deceased.married = True
    base.family.members = [m for m in base.family.members if m.relation != "spouse"]
    t = triage(base)
    assert t.route == Route.HISSA_CASE and t.issues and t.rules_status is None


def test_route_hissa_case_when_assumptions_needed(base):
    from hissa_rules.models import PropertyType
    base.record.property_type = PropertyType.UNKNOWN
    t = triage(base)
    assert t.rules_status == "COMPUTED_WITH_ASSUMPTIONS" and t.route == Route.HISSA_CASE


def test_dispute_beats_graph_issue(base):
    base.record.dispute = True
    base.family.deceased.declared_children = 99
    assert triage(base).route == Route.DLSA
