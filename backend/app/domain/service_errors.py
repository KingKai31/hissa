"""Errors the application layer raises for things that are not legal refusals.

Responsible for: a stable code plus a human reason for a missing case, an unknown person or a bad date.
Domain-level so every layer may raise it.
Must not: carry paths, SQL, identifiers of other tenants, or a stack trace.
"""
from enum import StrEnum


class ServiceErrorKind(StrEnum):
    """How the interface should present the error."""

    NOT_FOUND = "not_found"
    INVALID = "invalid"
    INTERNAL = "internal"


class ServiceError(Exception):
    """A request the service cannot act on, with a code the client can switch on."""

    def __init__(self, kind: ServiceErrorKind, code: str, reason: str) -> None:
        super().__init__(code)
        self.kind = kind
        self.code = code
        self.reason = reason


CASE_NOT_FOUND = "CASE_NOT_FOUND"
PERSON_NOT_IN_CASE = "PERSON_NOT_IN_CASE"
DATE_IN_FUTURE = "DATE_IN_FUTURE"
DATE_RANGE_BACKWARDS = "DATE_RANGE_BACKWARDS"
UNKNOWN_OBJECTION = "UNKNOWN_OBJECTION"
STORED_STATE_UNREADABLE = "STORED_STATE_UNREADABLE"


def case_not_found() -> ServiceError:
    """No such case for this caller."""
    return ServiceError(ServiceErrorKind.NOT_FOUND, CASE_NOT_FOUND, "No such case.")


def invalid(code: str, reason: str) -> ServiceError:
    """A well-formed request that names something the case does not hold."""
    return ServiceError(ServiceErrorKind.INVALID, code, reason)
