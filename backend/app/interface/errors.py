"""Stable client-facing error shape.

Responsible for: turning unexpected failures into a stable code plus the
correlation id, while the detail goes to the log against that id.
Must not: return a stack trace, SQL, path or internal identifier to the client.
"""
import logging

from fastapi.responses import JSONResponse
from starlette.requests import Request

from app.domain.context import get_correlation_id
from app.domain.propagation import CycleError

INTERNAL_ERROR_CODE = "internal_error"
INTERNAL_ERROR_STATUS = 500
CAUSAL_CYCLE_ERROR_CODE = "causal_cycle"
_log = logging.getLogger("hissa.errors")


def internal_error_response(_: Request, exc: Exception) -> JSONResponse:
    """Log the exception with the correlation id; return only code and id."""
    cid = get_correlation_id()
    _log.error("unhandled exception", exc_info=exc, extra={"error_type": type(exc).__name__})
    return JSONResponse(
        {"error": {"code": INTERNAL_ERROR_CODE, "correlation_id": cid}},
        status_code=INTERNAL_ERROR_STATUS,
        headers={"X-Correlation-ID": cid},
    )


def causal_cycle_response(_: Request, exc: Exception) -> JSONResponse:
    """A cycle in the causal graph is an internal invariant breach: stable code and id only."""
    cid = get_correlation_id()
    _log.error("causal cycle refused", exc_info=exc, extra={"error_type": CycleError.__name__})
    return JSONResponse(
        {"error": {"code": CAUSAL_CYCLE_ERROR_CODE, "correlation_id": cid}},
        status_code=INTERNAL_ERROR_STATUS,
        headers={"X-Correlation-ID": cid},
    )
