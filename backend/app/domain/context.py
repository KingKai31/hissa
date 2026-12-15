"""Ambient request context (correlation id) readable from every layer.

Responsible for: holding the per-request correlation id in a context variable.
Must not: know about HTTP, logging handlers, or any storage.
"""
from contextvars import ContextVar

CORRELATION_ID_UNSET = "-"

_correlation_id: ContextVar[str] = ContextVar("correlation_id", default=CORRELATION_ID_UNSET)


def get_correlation_id() -> str:
    """Return the correlation id of the current request, or the unset marker."""
    return _correlation_id.get()


def set_correlation_id(value: str) -> None:
    """Bind the correlation id for the current execution context."""
    _correlation_id.set(value)
