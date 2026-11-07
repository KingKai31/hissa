from datetime import date

import pytest
from conftest import member
from hissa_case.graph import IssueCode as C
from hissa_case.graph import build_graph
from hissa_case.models import Member
from hissa_rules import compute
from hissa_rules.models import Gender


def codes(ci, **kw):
    return {i.code for i in build_graph(ci, **kw).issues}


def test_clean_builds_and_computes(base):
    g = build_graph(base)
    assert g.ok and not g.issues
    assert compute(g.case).status.value == "COMPUTED"
    assert {p.id for p in g.case.persons} == {m.id for m in base.family.members}


def test_multigen_builds(base):
    from hissa_case.generator import generate_case
    from hissa_rules.models import State
    g = build_graph(generate_case(5, State.KA, ("multigen",)).input)
    assert g.ok
    assert compute(g.case).status.value == "COMPUTED"


def test_missing_spouse(base):
    base.family.members = [m for m in base.family.members if m.relation != "spouse"]
    assert C.MISSING_SPOUSE in codes(base)


def test_missing_children(base):
    base.family.members = [m for m in base.family.members if m.id != "Dg1"]
    r = build_graph(base)
    assert C.MISSING_CHILDREN in {i.code for i in r.issues} and r.case is None


def test_no_declaration_no_missing_issue(base):
    base.family.deceased.married = None
    base.family.deceased.declared_children = None
    base.family.members = [m for m in base.family.members if m.id != "W"]
    assert build_graph(base).ok  # never guesses: nothing declared, nothing flagged


def test_duplicate_person_fuzzy(base):
    s = member(base, "S1")
    dup = s.model_copy(update={"id": "S9", "name": s.name.replace("Patil", "Patil ").replace(" ", "  ")})
    base.family.members.append(dup)
    base.family.deceased.declared_children = None
    assert C.DUPLICATE_PERSON in codes(base)


def test_duplicate_person_cross_script(base):
    s = member(base, "S1")
    other = s.model_copy(update={"id": "S9", "name": "रमेश प्रकाश पाटील"})
    s.name = "Ramesh Prakash Patil"
    base.family.members.append(other)
    base.family.deceased.declared_children = None
    assert C.DUPLICATE_PERSON in codes(base)


def test_similar_brothers_not_duplicates(base):
    member(base, "S1").name = "Ramesh Prakash Patil"
    member(base, "S2").name = "Rameshwar Prakash Patil"
    assert C.DUPLICATE_PERSON not in codes(base)


def test_cycle(base):
    base.family.members += [
        Member(id="X", name="Xa", relation="son", gender=Gender.M, parent="Y"),
        Member(id="Y", name="Yb", relation="son", gender=Gender.M, parent="X"),
    ]
    base.family.deceased.declared_children = None
    assert C.CYCLE in codes(base)


@pytest.mark.parametrize("upd", [
    {"alive": False},  # dead, no death date
    {"death_date": date(2000, 1, 1)},  # alive with death date
    {"alive": False, "death_date": date(2999, 1, 1)},  # future
    {"alive": False, "death_date": date(2000, 1, 1), "is_minor": True},
])
def test_impossible_member_dates(base, upd):
    member(base, "S1").__dict__.update(upd)
    assert C.IMPOSSIBLE_DATE in codes(base)


def test_future_owner_death(base):
    assert C.IMPOSSIBLE_DATE in codes(base, as_of=date(2000, 1, 1))


def test_child_born_before_parent_matured(base):
    base.family.deceased.birth_year = 1950
    member(base, "S1").birth_year = 1955
    assert C.IMPOSSIBLE_DATE in codes(base)


def test_child_born_long_after_father_died(base):
    base.family.deceased.birth_year = 1940
    member(base, "S1").birth_year = base.family.deceased.death_date.year + 5
    assert C.IMPOSSIBLE_DATE in codes(base)


def test_unknown_relation(base):
    base.family.members.append(Member(id="U", name="Uma", relation="nephew", gender=Gender.M))
    assert C.UNKNOWN_RELATION in codes(base)


def test_gender_relation_mismatch(base):
    member(base, "S1").gender = Gender.F
    assert C.GENDER_RELATION_MISMATCH in codes(base)


def test_dangling_parent(base):
    base.family.members.append(Member(id="G", name="Gita", relation="daughter", gender=Gender.F, parent="nobody"))
    base.family.deceased.declared_children = None
    assert C.DANGLING_REF in codes(base)


def test_grandson_needs_parent(base):
    base.family.members.append(Member(id="G", name="Gopal", relation="grandson", gender=Gender.M))
    assert C.MISSING_PARENT_REF in codes(base)


def test_sibling_without_parents(base):
    base.family.members.append(Member(id="B", name="Bhau", relation="brother", gender=Gender.M))
    assert C.MISSING_PARENT_REF in codes(base)


def test_duplicate_id(base):
    base.family.members.append(member(base, "S1").model_copy(update={"name": "Other Name"}))
    assert C.DUPLICATE_ID in codes(base)


def test_siblings_link_through_declared_parents(base):
    base.family.deceased.declared_children = None
    base.family.members += [
        Member(id="F", name="Dnyan Patil", relation="father", gender=Gender.M, alive=False,
               death_date=date(1990, 1, 1)),
        Member(id="B", name="Bhau Patil", relation="brother", gender=Gender.M),
    ]
    g = build_graph(base)
    assert g.ok
    assert compute(g.case).status.value in ("COMPUTED", "COMPUTED_WITH_ASSUMPTIONS")  # Class I exist: brother excluded
