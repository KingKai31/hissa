"""Propositions about events, and the evidence links that bear on them.

Responsible for: the typed shape of Proposition and EvidenceLink.
Must not: compute an epistemic state, a strength or a staleness (Stream B).
"""
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class Stance(StrEnum):
    """Direction in which a piece of evidence bears on a proposition."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"


@dataclass(frozen=True)
class Proposition:
    """A claim about one event."""

    id: UUID
    event_id: UUID
    predicate: str


@dataclass(frozen=True)
class EvidenceLink:
    """A document bearing on a proposition. One document may link to many propositions."""

    id: UUID
    proposition_id: UUID
    document_id: UUID
    stance: Stance
    locator: str | None = None
