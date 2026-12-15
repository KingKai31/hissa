"""Multi-dimensional evidence profile with a partial order.

Responsible for: the nine independent dimensions of an evidence profile, the
partial-order comparison between profiles (which may answer INCOMPARABLE), and
the conservative meet used to combine profiles along a proof path.
Must not: assign a single rank, label or score to a profile; pick a winner
between incomparable profiles; perform I/O; import any other layer.
"""
from dataclasses import dataclass, fields
from enum import IntEnum, StrEnum


class Question(StrEnum):
    """The legal question a comparison is asked about."""

    TITLE = "title"
    POSSESSION = "possession"


class Ordering(StrEnum):
    """Result of comparing two profiles; INCOMPARABLE is a first-class answer."""

    GREATER = "greater"
    LESS = "less"
    EQUAL = "equal"
    INCOMPARABLE = "incomparable"


class SourceClass(StrEnum):
    """What kind of source a piece of evidence is. COMPOSITE is the bottom element:
    it only arises from the meet of two different classes along a proof path."""

    REGISTERED_INSTRUMENT = "registered_instrument"
    FISCAL_REGISTER = "fiscal_register"
    COURT_ORDER = "court_order"
    MUTATION_ENTRY = "mutation_entry"
    UNREGISTERED_DEED = "unregistered_deed"
    ORAL_STATEMENT = "oral_statement"
    COMPOSITE = "composite"


class Authenticity(IntEnum):
    """How far the document's genuineness has been checked."""

    UNCHECKED = 0
    FORMAT_CONSISTENT = 1
    ISSUER_MATCHED = 2


class Directness(IntEnum):
    """Distance between the source and the fact it speaks to."""

    HEARSAY = 0
    SECONDARY = 1
    PRIMARY = 2


class TemporalCoverage(IntEnum):
    """How much of the relevant period the evidence covers."""

    NONE = 0
    PARTIAL = 1
    FULL = 2


class IdentityLinkage(IntEnum):
    """How firmly the evidence is tied to the person or parcel in question."""

    UNLINKED = 0
    NAME_ONLY = 1
    IDENTIFIER_LINKED = 2


class ContradictionLevel(IntEnum):
    """Opposition recorded against this evidence; higher means less opposed."""

    OVERRIDDEN = 0
    DISPUTED = 1
    UNOPPOSED = 2


class AdministrativeStatus(IntEnum):
    """Standing of the entry in the issuing office's own records."""

    SUPERSEDED = 0
    PENDING = 1
    CURRENT = 2


class LegalStatus(IntEnum):
    """Standing of the evidence in law."""

    UNDER_CHALLENGE = 0
    UNTESTED = 1
    ESTABLISHED = 2


_DOMINANCE_PAIRS: dict[Question, frozenset[tuple[SourceClass, SourceClass]]] = {
    Question.TITLE: frozenset({
        (SourceClass.REGISTERED_INSTRUMENT, SourceClass.UNREGISTERED_DEED),
        (SourceClass.REGISTERED_INSTRUMENT, SourceClass.ORAL_STATEMENT),
        (SourceClass.COURT_ORDER, SourceClass.ORAL_STATEMENT),
        (SourceClass.UNREGISTERED_DEED, SourceClass.ORAL_STATEMENT),
    }),
    Question.POSSESSION: frozenset({
        (SourceClass.FISCAL_REGISTER, SourceClass.ORAL_STATEMENT),
        (SourceClass.MUTATION_ENTRY, SourceClass.ORAL_STATEMENT),
        (SourceClass.FISCAL_REGISTER, SourceClass.UNREGISTERED_DEED),
    }),
}
# Deliberately absent from both questions: (REGISTERED_INSTRUMENT, FISCAL_REGISTER) in either
# direction. Neither dominates the other on title or on possession.


def _close(pairs: frozenset[tuple[SourceClass, SourceClass]]) -> frozenset[tuple[SourceClass, SourceClass]]:
    closed = set(pairs)
    changed = True
    while changed:
        changed = False
        for a, b in list(closed):
            for c, d in list(closed):
                if b == c and (a, d) not in closed:
                    closed.add((a, d))
                    changed = True
    return frozenset(closed)


SOURCE_CLASS_DOMINANCE: dict[Question, frozenset[tuple[SourceClass, SourceClass]]] = {
    q: _close(p) for q, p in _DOMINANCE_PAIRS.items()
}


def _compare_source_class(a: SourceClass, b: SourceClass, question: Question) -> Ordering:
    if a == b:
        return Ordering.EQUAL
    if a == SourceClass.COMPOSITE:
        return Ordering.LESS
    if b == SourceClass.COMPOSITE:
        return Ordering.GREATER
    pairs = SOURCE_CLASS_DOMINANCE[question]
    if (a, b) in pairs:
        return Ordering.GREATER
    if (b, a) in pairs:
        return Ordering.LESS
    return Ordering.INCOMPARABLE


def _compare_ranks(a: int, b: int) -> Ordering:
    if a == b:
        return Ordering.EQUAL
    return Ordering.GREATER if a > b else Ordering.LESS


@dataclass(frozen=True)
class EvidenceProfile:
    """Nine independent dimensions. There is no aggregate field and none may be added."""

    source_class: SourceClass
    authenticity: Authenticity
    directness: Directness
    temporal_coverage: TemporalCoverage
    identity_linkage: IdentityLinkage
    corroboration: int
    contradiction: ContradictionLevel
    administrative_status: AdministrativeStatus
    legal_status: LegalStatus

    def __post_init__(self) -> None:
        if self.corroboration < 0:
            raise ValueError("corroboration is a count of independent sources and cannot be negative")


def compare(a: EvidenceProfile, b: EvidenceProfile, question: Question) -> Ordering:
    """Product-order comparison. GREATER only if a is at least b on every dimension and
    better on one; INCOMPARABLE when each is better on some dimension."""
    results: list[Ordering] = [_compare_source_class(a.source_class, b.source_class, question)]
    for f in fields(EvidenceProfile):
        if f.name == "source_class":
            continue
        results.append(_compare_ranks(int(getattr(a, f.name)), int(getattr(b, f.name))))
    if Ordering.INCOMPARABLE in results:
        return Ordering.INCOMPARABLE
    up = Ordering.GREATER in results
    down = Ordering.LESS in results
    if up and down:
        return Ordering.INCOMPARABLE
    if up:
        return Ordering.GREATER
    if down:
        return Ordering.LESS
    return Ordering.EQUAL


def meet(a: EvidenceProfile, b: EvidenceProfile) -> EvidenceProfile:
    """Weakest-link combination: a lower bound of both under every question.
    Two different source classes meet at COMPOSITE (conservative: never above either)."""
    source = a.source_class if a.source_class == b.source_class else SourceClass.COMPOSITE
    return EvidenceProfile(
        source_class=source,
        authenticity=min(a.authenticity, b.authenticity),
        directness=min(a.directness, b.directness),
        temporal_coverage=min(a.temporal_coverage, b.temporal_coverage),
        identity_linkage=min(a.identity_linkage, b.identity_linkage),
        corroboration=min(a.corroboration, b.corroboration),
        contradiction=min(a.contradiction, b.contradiction),
        administrative_status=min(a.administrative_status, b.administrative_status),
        legal_status=min(a.legal_status, b.legal_status),
    )


def maximal(profiles: list[EvidenceProfile], question: Question) -> list[EvidenceProfile]:
    """Profiles not strictly dominated by another in the list; incomparable ones all stay."""
    kept: list[EvidenceProfile] = []
    for p in profiles:
        if any(compare(q, p, question) == Ordering.GREATER for q in profiles):
            continue
        if p not in kept:
            kept.append(p)
    return kept


__all__ = [
    "AdministrativeStatus", "Authenticity", "ContradictionLevel", "Directness", "EvidenceProfile",
    "IdentityLinkage", "LegalStatus", "Ordering", "Question", "SourceClass", "TemporalCoverage",
    "compare", "maximal", "meet",
]
