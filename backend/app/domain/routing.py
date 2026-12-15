"""Routing key for jurisdiction resolution (shape only; resolution is Stream C).

Responsible for: the five-part tuple a router resolves to exactly one rule module.
Must not: resolve, default, or fall back to any statute.
"""
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class RouteKey:
    """(state, land class, personal law, tribal status, event date)."""

    state: str
    land_class: str
    personal_law: str
    tribal_status: str
    event_date: date | None
