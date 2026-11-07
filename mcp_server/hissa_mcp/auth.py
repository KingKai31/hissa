"""Bearer-token verification (secret from env MCP_AUTH_TOKEN) + x-api-key support for Lyzr."""
from __future__ import annotations

import hmac
import os
import time

from mcp.server.auth.provider import AccessToken


class StaticTokenVerifier:
    def __init__(self, secret: str):
        if not secret:
            raise ValueError("MCP_AUTH_TOKEN must be set")
        self._secret = secret.encode()

    async def verify_token(self, token: str) -> AccessToken | None:
        if hmac.compare_digest(token.encode(), self._secret):
            return AccessToken(token="***", client_id="hissa-client", scopes=[],
                               expires_at=int(time.time()) + 3600)
        return None


class ApiKeyMiddleware:
    """ASGI: if no Authorization header but x-api-key is present, treat the key as a bearer token."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = list(scope["headers"])
            names = {k.lower() for k, _ in headers}
            if b"authorization" not in names:
                for k, v in headers:
                    if k.lower() == b"x-api-key":
                        headers.append((b"authorization", b"Bearer " + v))
                        scope = {**scope, "headers": headers}
                        break
        await self.app(scope, receive, send)


def secret_from_env() -> str:
    s = os.environ.get("MCP_AUTH_TOKEN", "")
    if not s:
        raise RuntimeError("MCP_AUTH_TOKEN is not set; refusing to start unauthenticated")
    return s
