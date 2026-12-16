"""Parcel lineage: versions in a directed acyclic graph, with survey labels.

Responsible for: the typed shape of versions, transitions and labels.
Must not: treat a survey number as an identity or key.
"""
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID


class TransitionKind(StrEnum):
    """How a child parcel version derives from a parent."""

    SPLIT = "split"
    MERGE = "merge"
    RESURVEY = "resurvey"
    RENUMBER = "renumber"


@dataclass(frozen=True)
class ParcelVersion:
    """One node of the lineage graph."""

    id: UUID
    lineage_id: UUID


@dataclass(frozen=True)
class SurveyLabel:
    """A survey number a version carried during an interval. A label, not an identity."""

    parcel_version_id: UUID
    survey_no: str
    hissa_no: str | None
    valid_from: date | None
    valid_to: date | None
