"""Correlation-id middleware.

Responsible for: giving every request a correlation id, exposing it on the
response, and binding it for logging.
Must not: trust a client-supplied id unless it matches the safe pattern.
"""
import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.domain.context import set_correlation_id

CORRELATION_HEADER = "X-Correlation-ID"
_SAFE_ID = re.compile(r"[A-Za-z0-9\-]{8,64}")


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Adopt a well-formed inbound id or mint a new one."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        inbound = request.headers.get(CORRELATION_HEADER, "")
        cid = inbound if _SAFE_ID.fullmatch(inbound) else uuid.uuid4().hex
        set_correlation_id(cid)
        response = await call_next(request)
        response.headers[CORRELATION_HEADER] = cid
        return response
