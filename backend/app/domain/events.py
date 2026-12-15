"""Juridical events: the root objects of the ontology.

Responsible for: event kinds and the five distinct dates an event can carry.
Must not: collapse the five dates into one, hold a document, or select rules.
"""
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class EventKind(StrEnum):
    """Kind of legal occurrence."""

    DEATH = "death"
    BIRTH = "birth"
    MARRIAGE = "marriage"
    ADOPTION = "adoption"
    PARTITION = "partition"
    GRANT = "grant"
    TRANSFER = "transfer"
    WILL = "will"
    COURT_ORDER = "court_order"
    MUTATION = "mutation"
    RESURVEY = "resurvey"


@dataclass(frozen=True)
class EventDates:
    """The five dates of an event. Each is independent and may be unknown."""

    alleged_occurred_on: date | None = None
    document_created_on: date | None = None
    authority_recorded_on: date | None = None
    system_learned_on: date | None = None
    independently_verified_on: date | None = None
