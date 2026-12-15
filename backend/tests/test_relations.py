"""Kinship distinctions: blood type, step, adoption, void/voidable marriage."""
import uuid
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.domain.relations import (
    KinScope,
    Parentage,
    ParentChildLink,
    SiblingBlood,
    is_son_or_daughter_s15_1_a,
    kin_scope,
    prefers_full_blood,
    sibling_blood,
)
from app.domain.relations import ParentChildBasis as B
from app.domain.relations import ParentsMarriage as M

P, C = uuid.UUID(int=10), uuid.UUID(int=11)
F, M1, M2, F2 = (uuid.UUID(int=i) for i in (20, 21, 22, 23))
DEATH = date(2020, 1, 1)


def link(basis, **kw):
    return ParentChildLink(P, C, basis, **kw)


def test_full_half_uterine_blood():
    assert sibling_blood(Parentage(F, M1), Parentage(F, M1)) is SiblingBlood.FULL
    assert sibling_blood(Parentage(F, M1), Parentage(F, M2)) is SiblingBlood.HALF
    assert sibling_blood(Parentage(F, M1), Parentage(F2, M1)) is SiblingBlood.UTERINE
    assert sibling_blood(Parentage(F, M1), Parentage(F2, M2)) is SiblingBlood.NONE


def test_unknown_parents_never_match():
    assert sibling_blood(Parentage(None, None), Parentage(None, None)) is SiblingBlood.NONE


def test_s18_full_blood_preferred_over_half():
    assert prefers_full_blood(SiblingBlood.HALF, SiblingBlood.FULL) is SiblingBlood.FULL
    assert prefers_full_blood(SiblingBlood.FULL, SiblingBlood.FULL) is None
    assert prefers_full_blood(SiblingBlood.FULL, SiblingBlood.UTERINE) is None


@given(st.sampled_from([None, F, F2]), st.sampled_from([None, M1, M2]),
       st.sampled_from([None, F, F2]), st.sampled_from([None, M1, M2]))
def test_sibling_blood_is_symmetric(f1, m1, f2, m2):
    assert sibling_blood(Parentage(f1, m1), Parentage(f2, m2)) is sibling_blood(Parentage(f2, m2), Parentage(f1, m1))


def test_stepchild_is_not_son_or_daughter_lachman_singh():
    lk = link(B.STEP)
    assert not is_son_or_daughter_s15_1_a(lk, DEATH)
    assert kin_scope(lk, DEATH) is KinScope.NONE


def test_natural_child_is_son_or_daughter_and_distinct_from_step():
    nat, step = link(B.NATURAL), link(B.STEP)
    assert is_son_or_daughter_s15_1_a(nat, DEATH) and not is_son_or_daughter_s15_1_a(step, DEATH)
    assert kin_scope(nat, DEATH) is KinScope.ALL_KIN


def test_adopted_child_counts_from_adoption_date_only():
    lk = link(B.ADOPTED, adoption_date=date(2010, 5, 1))
    assert is_son_or_daughter_s15_1_a(lk, DEATH)
    assert not is_son_or_daughter_s15_1_a(lk, date(2009, 1, 1))
    assert not is_son_or_daughter_s15_1_a(link(B.ADOPTED), DEATH)


def test_adoption_severs_natural_link_from_adoption_date():
    lk = link(B.NATURAL, severed_by_adoption_on=date(2010, 5, 1))
    assert is_son_or_daughter_s15_1_a(lk, date(2010, 4, 30))
    assert not is_son_or_daughter_s15_1_a(lk, DEATH)
    assert kin_scope(lk, DEATH) is KinScope.NONE


@pytest.mark.parametrize("marriage", [M.VOID, M.VOIDABLE])
def test_void_voidable_marriage_child_takes_from_parents_only(marriage):
    lk = link(B.NATURAL, parents_marriage=marriage)
    assert is_son_or_daughter_s15_1_a(lk, DEATH)
    assert kin_scope(lk, DEATH) is KinScope.PARENTS_ONLY


def test_valid_marriage_child_takes_from_all_kin():
    assert kin_scope(link(B.NATURAL, parents_marriage=M.VALID), DEATH) is KinScope.ALL_KIN
