"""Identity linkage between two person records, as graded evidence rather than a verdict.

Responsible for: grading how strongly two records point at one human, from name agreement
(including cross-script variants), shared attributes, independent attestation, and homonym
ambiguity. Must not: return a boolean "same person", or compute anything about shares.

Name agreement across Kannada, Devanagari (Marathi) and Latin uses a consonant skeleton, a
heuristic: it grades a variant as MODERATE at most, never as proof.
"""
import re
import unicodedata
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from uuid import UUID


class Level(IntEnum):
    """Ordinal level of one evidence dimension."""

    NONE = 0
    WEAK = 1
    MODERATE = 2
    STRONG = 3


class LinkStrength(StrEnum):
    """Overall strength of a linkage. CONFLICTED means evidence points both ways."""

    NONE = "none"
    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"
    CONFLICTED = "conflicted"


STRONG_MIN_SCORE = 6
MODERATE_MIN_SCORE = 4
WEAK_MIN_SCORE = 1
DISCRIMINATING_LEVEL = Level.MODERATE
ATTRIBUTE_STRONG_COUNT = 2

_HONORIFICS = frozenset({"shri", "shree", "sri", "smt", "shrimati", "kumari", "mr", "mrs", "late"})
_LATIN_VOWELS = "aeiouy"
_INDIC_BLOCKS = ("KANNADA", "DEVANAGARI")
_VOWEL_TOKENS = frozenset({"A", "AA", "I", "II", "U", "UU", "E", "EE", "AI", "O", "OO", "AU", "R", "RR", "L", "LL"})


def _is_indic(ch: str) -> bool:
    return unicodedata.name(ch, "").startswith(_INDIC_BLOCKS)


def _indic_skeleton(text: str) -> str:
    out: list[str] = []
    for ch in text:
        name = unicodedata.name(ch, "")
        if not name.startswith(_INDIC_BLOCKS) or " LETTER " not in name:
            continue
        token = name.rsplit(" ", 1)[-1]
        if token in _VOWEL_TOKENS:
            continue
        consonant = token[:-1] if token.endswith("A") and len(token) > 1 else token
        out.append(consonant[:1])
    return "".join(out)


def _latin_skeleton(text: str) -> str:
    t = re.sub(r"[^a-z]", "", text.casefold())
    t = t.replace("w", "v").replace("z", "j")
    t = re.sub(r"(?<=[a-z])h", "", t)
    t = "".join(c for c in t if c not in _LATIN_VOWELS)
    return re.sub(r"(.)\1+", r"\1", t)


def normalise(name: str) -> str:
    """Casefolded, honorific-free, whitespace-collapsed form of a name."""
    parts = [p for p in re.split(r"[\s.]+", name.casefold().strip()) if p and p not in _HONORIFICS]
    return " ".join(parts)


def skeleton(name: str) -> str:
    """Script-independent consonant skeleton used to compare transliterations."""
    n = normalise(name)
    indic = "".join(ch for ch in n if _is_indic(ch))
    return _latin_skeleton(_indic_skeleton(indic) if indic else n)


@dataclass(frozen=True)
class PersonRecord:
    """A person as one document or entry presents them. attributes: e.g. father_name, dob, village."""

    id: UUID
    name: str
    attributes: tuple[tuple[str, str], ...] = ()
    descriptor: str | None = None


@dataclass(frozen=True)
class LinkageEvidence:
    """Evidence about whether records a and b are the same human."""

    a: PersonRecord
    b: PersonRecord
    independent_identity_confirmations: int = 0
    descriptor_resolves_to_other: bool = False
    homonyms_in_family: int = 0


@dataclass(frozen=True)
class LinkageProfile:
    """Per-dimension levels, the conflict flag, and the derived overall strength."""

    name: Level
    attributes: Level
    attestation: Level
    homonym_ambiguity: bool
    conflicting_attributes: tuple[str, ...]
    strength: LinkStrength


def _name_level(ev: LinkageEvidence) -> Level:
    if normalise(ev.a.name) and normalise(ev.a.name) == normalise(ev.b.name):
        return Level.STRONG
    sa, sb = skeleton(ev.a.name), skeleton(ev.b.name)
    if sa and sa == sb:
        return Level.MODERATE
    if ev.descriptor_resolves_to_other:
        return Level.WEAK
    return Level.NONE


def _attribute_agreement(ev: LinkageEvidence) -> tuple[int, tuple[str, ...]]:
    da, db = dict(ev.a.attributes), dict(ev.b.attributes)
    agree = 0
    conflicts: list[str] = []
    for key in sorted(da.keys() & db.keys()):
        if skeleton(da[key]) == skeleton(db[key]) and (skeleton(da[key]) or da[key] == db[key]):
            agree += 1
        elif da[key] != db[key]:
            conflicts.append(key)
    return agree, tuple(conflicts)


def _attestation_level(count: int) -> Level:
    return Level.NONE if count <= 0 else Level.MODERATE if count == 1 else Level.STRONG


def grade_linkage(ev: LinkageEvidence) -> LinkageProfile:
    """Grade the linkage. Conflicting attributes yield CONFLICTED; a shared name borne by
    others in the family caps the result at WEAK unless attributes or attestation discriminate."""
    name = _name_level(ev)
    agree, conflicts = _attribute_agreement(ev)
    attrs = Level.NONE if agree == 0 else Level.MODERATE if agree < ATTRIBUTE_STRONG_COUNT else Level.STRONG
    attest = _attestation_level(ev.independent_identity_confirmations)
    ambiguous = ev.homonyms_in_family > 0
    score = int(name) + int(attrs) + int(attest)
    if conflicts:
        strength = LinkStrength.CONFLICTED
    else:
        if score >= STRONG_MIN_SCORE:
            strength = LinkStrength.STRONG
        elif score >= MODERATE_MIN_SCORE:
            strength = LinkStrength.MODERATE
        elif score >= WEAK_MIN_SCORE:
            strength = LinkStrength.WEAK
        else:
            strength = LinkStrength.NONE
        discriminated = attrs >= DISCRIMINATING_LEVEL or attest >= DISCRIMINATING_LEVEL
        if ambiguous and not discriminated and strength in (LinkStrength.STRONG, LinkStrength.MODERATE):
            strength = LinkStrength.WEAK
    return LinkageProfile(name, attrs, attest, ambiguous, conflicts, strength)
