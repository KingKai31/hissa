"""Lyzr client. Live when LYZR_API_KEY is set, otherwise a mock transport replays recorded responses.

Endpoints/auth are UNVERIFIED (docs/research/integration_specs.md was not available): marked `# UNVERIFIED`.
Confirm against Lyzr docs before going live."""
import hashlib
import hmac
import os
import time
from typing import Any, Optional

import httpx
from pydantic import BaseModel

from . import schemas
from .mock import mock_transport

BASE_URL = "https://agent-prod.studio.lyzr.ai/v3"  # UNVERIFIED
AUTH_HEADER = "x-api-key"  # UNVERIFIED
SIG_HEADER = "X-Hissa-Signature"
TERMINAL = {"completed", "failed", "cancelled", "waiting_approval"}  # UNVERIFIED status names


class LyzrError(RuntimeError):
    pass


def sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(secret: Optional[str], body: bytes, header: Optional[str]) -> bool:
    """Constant-time HMAC-SHA256 check. Empty secret or missing header always fails."""
    if not secret or not header:
        return False
    return hmac.compare_digest(sign(secret, body), header.removeprefix("sha256="))


class LyzrClient:
    def __init__(self, api_key: Optional[str] = None, base_url: str = BASE_URL,
                 transport: Optional[httpx.BaseTransport] = None, webhook_secret: Optional[str] = None):
        self.api_key = api_key if api_key is not None else os.environ.get("LYZR_API_KEY")
        self.webhook_secret = webhook_secret or os.environ.get("LYZR_WEBHOOK_SECRET")
        self.live = bool(self.api_key) and transport is None
        if transport is None and not self.api_key:
            transport = mock_transport()
        headers = {AUTH_HEADER: self.api_key or "mock", "Content-Type": "application/json"}
        self.http = httpx.Client(base_url=base_url, headers=headers, transport=transport, timeout=30)

    def _call(self, method: str, path: str, **kw) -> dict:
        r = self.http.request(method, path, **kw)
        if r.status_code >= 400:
            raise LyzrError(f"{method} {path} -> {r.status_code}")
        return r.json()

    def create_agent(self, spec: dict) -> dict:
        body = {"name": spec["name"], "system_prompt": spec["system_prompt"], "model": spec["model"],
                "temperature": spec.get("temperature", 0.0), "tools": spec["mcp_tools"]}
        return self._call("POST", "/agents/", json=body)  # UNVERIFIED

    def run_agent(self, agent_id: str, message: str, session_id: str = "s", user_id: str = "hissa",
                  schema: Optional[type[BaseModel]] = None) -> Any:
        out = self._call("POST", "/inference/chat/", json={
            "user_id": user_id, "agent_id": agent_id, "session_id": session_id, "message": message})  # UNVERIFIED
        text = out["response"]
        return schema.model_validate_json(text) if schema else text

    def execute_workflow(self, flow_id: str, payload: dict) -> dict:
        return self._call("POST", "/workflows/execute", json={"flow_id": flow_id, "input": payload})  # per task spec

    def workflow_status(self, execution_id: str) -> dict:
        return self._call("GET", f"/workflows/executions/{execution_id}")  # UNVERIFIED

    def poll(self, execution_id: str, interval: float = 1.0, timeout: float = 60.0) -> dict:
        end = time.monotonic() + timeout
        while True:
            st = self.workflow_status(execution_id)
            if st["status"] in TERMINAL:
                return st
            if time.monotonic() > end:
                raise LyzrError(f"timeout waiting for {execution_id}")
            time.sleep(interval)

    def resolve_approval(self, approval_id: str, approved: bool, comment: str = "", operator: str = "") -> dict:
        body = {"decision": "approved" if approved else "rejected", "comment": comment, "resolved_by": operator}
        return self._call("POST", f"/approvals/{approval_id}/resolve", json=body)  # per task spec


def parse_agent_output(agent: str, raw: str):
    """Validate raw agent JSON against the agent's schema. Raises pydantic.ValidationError on bad output."""
    model = {"intake": schemas.IntakeFacts, "reach": schemas.ReachOutput, "planner": schemas.PlannerOutput}[agent]
    return model.model_validate_json(raw)
