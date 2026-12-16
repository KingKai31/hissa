"""Time source abstraction.

Responsible for: the Clock protocol so time is injected, never read ambiently.
Must not: call datetime.now() outside SystemClock; tests must inject their own clock.
"""
from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    """A source of timezone-aware UTC instants."""

    def now(self) -> datetime:
        """Return the current instant, timezone-aware."""
        ...


class SystemClock:
    """Production clock; the only place the wall clock is read."""

    def now(self) -> datetime:
        """Return the current UTC instant."""
        return datetime.now(UTC)
