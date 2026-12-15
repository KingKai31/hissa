"""The default pack: the family-facing output layer, which carries no figure of any kind.

Responsible for: the typed shape of the default pack, the evidence card, the mutation banner, negative
searches, and staleness and supersession of an issued pack.
Must not: hold, accept or compute a portion of land for any person. There is deliberately no field for one.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID

from app.domain import wording


@dataclass(frozen=True)
class EvidenceCard:
    """Three phrases that replace the old evidence labels. Each is a separate, true statement."""

    document_exists: str = wording.CARD_DOCUMENT_EXISTS
    office_recorded: str = wording.CARD_OFFICE_RECORDED
    legal_truth_not_settled: str = wording.CARD_LEGAL_TRUTH_NOT_SETTLED


@dataclass(frozen=True)
class MutationBanner:
    """Shown wherever a mutation entry appears; quotes the two judgments."""

    title: str = wording.MUTATION_BANNER_TITLE
    body: str = wording.MUTATION_BANNER_BODY
    quotes: tuple[tuple[str, str], ...] = (
        (wording.CITE_BHIMABAI, wording.QUOTE_BHIMABAI),
        (wording.CITE_KARAM_SINGH, wording.QUOTE_KARAM_SINGH),
    )


@dataclass(frozen=True)
class NegativeSearch:
    """A register that was searched and returned nothing."""

    register: str
    searched_on: date

    def statement(self) -> str:
        return wording.negative_search(self.register, self.searched_on)


@dataclass(frozen=True)
class PackStanding:
    """Whether an issued pack can still be relied on."""

    stale: bool
    superseded_by: UUID | None
    notes: tuple[str, ...]


def standing(issued_at: datetime, evidence_changed_at: datetime | None, superseded_by: UUID | None) -> PackStanding:
    """A pack is stale when any evidence it rests on changed after it was issued."""
    stale = evidence_changed_at is not None and evidence_changed_at > issued_at
    notes: list[str] = []
    if stale:
        notes.append(wording.STALE_NOTE)
    if superseded_by is not None:
        notes.append(wording.SUPERSEDED_NOTE)
    return PackStanding(stale=stale, superseded_by=superseded_by, notes=tuple(notes))


@dataclass(frozen=True)
class DefaultPack:
    """What a family is shown by default. No field here may carry a portion of land."""

    case_id: UUID
    issued_at: datetime
    standing: PackStanding
    evidence_card: EvidenceCard = field(default_factory=EvidenceCard)
    mutation_banner: MutationBanner | None = None
    negative_searches: tuple[NegativeSearch, ...] = ()
    record_check_name: str = wording.RECORD_CHECK_NAME
    note: str = wording.NO_FIGURE_NOTE
