"""Stable client-facing error shape.

Responsible for: turning every refusal, service error, validation failure and unexpected failure into a stable
code plus a human reason plus the correlation id, while the detail goes to the log against that id.
Must not: return a stack trace, SQL, path or internal identifier to the client.
"""
import logging
from typing import Any

from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.requests import Request

from app.domain.context import get_correlation_id
from app.domain.propagation import CycleError
from app.domain.refusals import RefusalCode, RefusalError
from app.domain.service_errors import ServiceError, ServiceErrorKind

INTERNAL_ERROR_CODE = "internal_error"
INTERNAL_ERROR_STATUS = 500
INTERNAL_ERROR_REASON = "Something went wrong on our side. Quote the reference when you ask for help."
CAUSAL_CYCLE_ERROR_CODE = "causal_cycle"
CAUSAL_CYCLE_REASON = "The recorded evidence contains a circular dependency, so it cannot be assessed."
VALIDATION_ERROR_CODE = "INVALID_REQUEST"
VALIDATION_ERROR_REASON = "The request is malformed or names a value we do not accept."
VALIDATION_ERROR_STATUS = 422
LIFECYCLE_PATH_MARKER = "/lifecycle"
CASE_READ_SUFFIXES = ("/documents", "/defects")
CONFLICT_STATUS = 409
REFUSAL_STATUS = 422
NOT_FOUND_STATUS = 404
CONFLICT_CODES = frozenset({
    RefusalCode.CASE_SUSPENDED, RefusalCode.CASE_TERMINAL, RefusalCode.INVALID_TRANSITION,
    RefusalCode.PERIOD_NOT_CONFIGURED, RefusalCode.PERIOD_INVALID,
})
_log = logging.getLogger("hissa.errors")


def envelope(code: str, reason: str, status: int, **extra: Any) -> JSONResponse:
    """The one error body: code, reason, correlation id (plus basis and detail for refusals)."""
    cid = get_correlation_id()
    body = {"code": code, "reason": reason, "correlation_id": cid, **extra}
    return JSONResponse({"error": body}, status_code=status, headers={"X-Correlation-ID": cid})


def internal_error_response(_: Request, exc: Exception) -> JSONResponse:
    """Log the exception with the correlation id; return only code, reason and id."""
    _log.error("unhandled exception", exc_info=exc, extra={"error_type": type(exc).__name__})
    return envelope(INTERNAL_ERROR_CODE, INTERNAL_ERROR_REASON, INTERNAL_ERROR_STATUS)


def causal_cycle_response(_: Request, exc: Exception) -> JSONResponse:
    """A cycle in the causal graph is an internal invariant breach: stable code and id only."""
    _log.error("causal cycle refused", exc_info=exc, extra={"error_type": CycleError.__name__})
    return envelope(CAUSAL_CYCLE_ERROR_CODE, CAUSAL_CYCLE_REASON, INTERNAL_ERROR_STATUS)


def refusal_response(_: Request, exc: Exception) -> JSONResponse:
    """A domain refusal: its catalogue code, reason, basis and any case-specific detail."""
    if not isinstance(exc, RefusalError):
        return internal_error_response(_, exc)
    r = exc.refusal
    status = CONFLICT_STATUS if r.code in CONFLICT_CODES else REFUSAL_STATUS
    return envelope(r.code.value, r.reason, status, rests_on=r.rests_on,
                    resolving_document=r.resolving_document, detail=r.detail)


def service_error_response(_: Request, exc: Exception) -> JSONResponse:
    """An application-level error; an unreadable stored state is internal and its cause is logged."""
    if not isinstance(exc, ServiceError):
        return internal_error_response(_, exc)
    if exc.kind is ServiceErrorKind.INTERNAL:
        _log.error("stored state unreadable", exc_info=exc, extra={"error_type": exc.code})
        return envelope(INTERNAL_ERROR_CODE, INTERNAL_ERROR_REASON, INTERNAL_ERROR_STATUS)
    status = NOT_FOUND_STATUS if exc.kind is ServiceErrorKind.NOT_FOUND else REFUSAL_STATUS
    return envelope(exc.code, exc.reason, status)


async def validation_error_response(request: Request, exc: Exception) -> JSONResponse:
    """Lifecycle routes and case reads get the stable envelope; legacy routes keep FastAPI's own 422 body."""
    path = request.url.path
    if LIFECYCLE_PATH_MARKER in path or (request.method == "GET" and path.endswith(CASE_READ_SUFFIXES)):
        _log.info("request rejected at the boundary", extra={"error_type": type(exc).__name__})
        return envelope(VALIDATION_ERROR_CODE, VALIDATION_ERROR_REASON, VALIDATION_ERROR_STATUS)
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    return await request_validation_exception_handler(request, exc)
