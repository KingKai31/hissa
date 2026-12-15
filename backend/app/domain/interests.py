"""Interest: a right held by a person in one specific parcel version.

Responsible for: the typed shape of an interest.
Must not: carry any quantity of the right; no fraction or portion exists here.
"""
from dataclasses import dataclass
from datetime import date
from uuid import UUID


@dataclass(frozen=True)
class Interest:
    """A right of a person in a parcel version, over an interval."""

    id: UUID
    person_id: UUID
    parcel_version_id: UUID
    right_kind: str
    held_from: date | None = None
    held_to: date | None = None
