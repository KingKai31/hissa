"""Kinship distinctions the law draws: blood type, step, adoption, void/voidable marriage.

Responsible for: classifying parent-child links and sibling blood, and stating whose property
a child can take from. Must not: compute shares or select a rule pack.

Sources: HSA s.3(1)(d)-(e) (half and uterine blood), s.15(1)(a) and Lachman Singh AIR 1987 SC 1616
(stepchildren are not sons/daughters), s.18 (full-blood preference), HAMA s.12 (adoption),
HMA s.16 and Revanasiddappa (2023) (children of void/voidable marriages).
"""
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID


class ParentChildBasis(StrEnum):
    """How a parent-child link arose."""

    NATURAL = "natural"
    STEP = "step"
    ADOPTED = "adopted"


class ParentsMarriage(StrEnum):
    """Status of the natural parents' marriage; meaningful for NATURAL links only."""

    VALID = "valid"
    VOID = "void"
    VOIDABLE = "voidable"
    NONE = "none"


class SiblingBlood(StrEnum):
    """Blood relationship between two siblings."""

    FULL = "full"
    HALF = "half"
    UTERINE = "uterine"
    STEP = "step"
    ADOPTIVE = "adoptive"
    NONE = "none"


class KinScope(StrEnum):
    """Whose property a child can take from, by virtue of the link."""

    ALL_KIN = "all_kin"
    PARENTS_ONLY = "parents_only"
    NONE = "none"


@dataclass(frozen=True)
class ParentChildLink:
    """One parent-child link. adoption_date set on an ADOPTED link; severed_by_adoption_on on
    the NATURAL link once the child is adopted away (HAMA s.12)."""

    parent_id: UUID
    child_id: UUID
    basis: ParentChildBasis
    parents_marriage: ParentsMarriage = ParentsMarriage.VALID
    adoption_date: date | None = None
    severed_by_adoption_on: date | None = None


@dataclass(frozen=True)
class Parentage:
    """A person's natural father and mother, either may be unknown."""

    father: UUID | None
    mother: UUID | None


def is_son_or_daughter_s15_1_a(link: ParentChildLink, on: date) -> bool:
    """Whether the child counts as the parent's son or daughter for HSA s.15(1)(a) on date `on`.

    Step children never do. Adopted children do from the adoption date. A natural link
    severed by adoption stops counting from the severance date. Children of void and
    voidable marriages count as the parents' children (HMA s.16).
    """
    if link.basis is ParentChildBasis.STEP:
        return False
    if link.basis is ParentChildBasis.ADOPTED:
        return link.adoption_date is not None and link.adoption_date <= on
    if link.severed_by_adoption_on is not None and link.severed_by_adoption_on <= on:
        return False
    return True


def kin_scope(link: ParentChildLink, on: date) -> KinScope:
    """Whose property the child takes from: all kin, the parents' only, or nobody's."""
    if not is_son_or_daughter_s15_1_a(link, on):
        return KinScope.NONE
    if link.basis is ParentChildBasis.NATURAL and link.parents_marriage in (
        ParentsMarriage.VOID,
        ParentsMarriage.VOIDABLE,
    ):
        return KinScope.PARENTS_ONLY
    return KinScope.ALL_KIN


def sibling_blood(a: Parentage, b: Parentage) -> SiblingBlood:
    """Blood between two siblings from their natural parentage. Unknown parents never match."""
    same_father = a.father is not None and a.father == b.father
    same_mother = a.mother is not None and a.mother == b.mother
    if same_father and same_mother:
        return SiblingBlood.FULL
    if same_father:
        return SiblingBlood.HALF
    if same_mother:
        return SiblingBlood.UTERINE
    return SiblingBlood.NONE


def prefers_full_blood(x: SiblingBlood, y: SiblingBlood) -> SiblingBlood | None:
    """HSA s.18: of two claimants alike in degree, full blood is preferred over half blood.
    Returns the preferred blood type, or None when the preference does not decide. Uterine
    blood is not named in s.18, so it never decides here (open question for counsel)."""
    if {x, y} == {SiblingBlood.FULL, SiblingBlood.HALF}:
        return SiblingBlood.FULL
    return None
