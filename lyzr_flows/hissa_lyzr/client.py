"""Lyzr client. Live when LYZR_API_KEY is set, otherwise a mock transport replays recorded responses.

Endpoints/auth per official Lyzr docs (Nov 2026). Still UNVERIFIED: agent-create body shape, and whether
the approval id equals pending_approval.awakeable_id."""
import hmac
import json
import os
import time
from typing import Any, Optional

import httpx
from pydantic import BaseModel

from . import schemas
from .mock import mock_transport

AGENT_BASE = "https://agent-prod.studio.lyzr.ai/v3"
FLOW_BASE = "https://inference.studio.lyzr.ai/api"
AUTH_HEADER = "x-api-key"
SECRET_HEADER = "X-Webhook-Secret"
TERMINAL = {"completed", "failed", "cancelled"}
PAUSED = "paused"  # waiting on approval; pending_approval{awakeable_id, node} is present
MAX_BODY = 8 * 1024 * 1024  # documented 8 MiB request limit


class LyzrError(RuntimeError):
    def __init__(self, msg: str, status: Optional[int] = None):
        super().__init__(msg)
        self.status = status


class AlreadyResolved(LyzrError):
    """409 from /approvals/{id}/resolve."""


def check_webhook_secret(expected: Optional[str], header: Optional[str]) -> bool:
    """Inbound webhooks carry the plain X-Webhook-Secret header. Constant-time compare; empty never matches."""
    return bool(expected) and bool(header) and hmac.compare_digest(expected, header)


class LyzrClient:
    def __init__(self, api_key: Optional[str] = None, transport: Optional[httpx.BaseTransport] = None,
                 agent_base: str = AGENT_BASE, flow_base: str = FLOW_BASE, retries: int = 2, backoff: float = 1.0):
        self.api_key = api_key if api_key is not None else os.environ.get("LYZR_API_KEY")
        self.live = bool(self.api_key) and transport is None
        if transport is None and not self.api_key:
            transport = mock_transport()
        self.agent_base, self.flow_base = agent_base, flow_base
        self.retries, self.backoff = retries, backoff
        headers = {AUTH_HEADER: self.api_key or "mock", "Content-Type": "application/json"}
        self.http = httpx.Client(headers=headers, transport=transport, timeout=30)

    def _call(self, method: str, url: str, **kw) -> dict:
        if "json" in kw and len(json.dumps(kw["json"]).encode()) > MAX_BODY:
            raise LyzrError("request body exceeds 8 MiB limit")
        for attempt in range(self.retries + 1):
            r = self.http.request(method, url, **kw)
            if r.status_code == 503 and attempt < self.retries:  # documented: retry
                time.sleep(self.backoff * 2 ** attempt)
                continue
            break
        if r.status_code == 401:
            raise LyzrError("401: bad API key", 401)
        if r.status_code == 409:
            raise AlreadyResolved(f"{method} {url} -> 409", 409)
        if r.status_code >= 400:
            raise LyzrError(f"{method} {url} -> {r.status_code}", r.status_code)
        return r.json()

    def create_agent(self, spec: dict) -> dict:
        """Returns {agent_id: ...}. Body shape UNVERIFIED (only the endpoint is documented)."""
        body = {"name": spec["name"], "system_prompt": spec["system_prompt"], "model": spec["model"],
                "temperature": spec.get("temperature", 0.0), "tools": spec["mcp_tools"]}
        return self._call("POST", f"{self.agent_base}/agents/", json=body)

    def run_agent(self, agent_id: str, message: str, session_id: str, user_id: str = "hissa",
                  system_prompt_variables: Optional[dict] = None, schema: Optional[type[BaseModel]] = None) -> Any:
        """session_id must be stable per case/heir: it is the agent's memory."""
        body = {"user_id": user_id, "agent_id": agent_id, "session_id": session_id, "message": message}
        if system_prompt_variables:
            body["system_prompt_variables"] = system_prompt_variables
        text = self._call("POST", f"{self.agent_base}/inference/chat/", json=body)["response"]
        return schema.model_validate_json(text) if schema else text

    def execute_workflow(self, workflow_id: str, payload: dict, webhook_secret: Optional[str] = None) -> dict:
        """202 {execution_id, status:'running'}. Auth: x-api-key; X-Webhook-Secret is also sent when given."""
        return self._call("POST", f"{self.flow_base}/workflows/execute",
                          json={"workflow_id": workflow_id, "input": [payload]}, headers=_hdr(webhook_secret))

    def execution(self, execution_id: str) -> dict:
        """status in running|completed|failed|cancelled|paused; paused carries pending_approval{awakeable_id, node}."""
        return self._call("GET", f"{self.flow_base}/executions/{execution_id}")

    def poll(self, execution_id: str, interval: float = 1.0, timeout: float = 60.0) -> dict:
        """Return at a terminal status, or at `paused` (an approval is pending) so the caller can resolve it."""
        end = time.monotonic() + timeout
        while True:
            st = self.execution(execution_id)
            if st["status"] in TERMINAL or st["status"] == PAUSED:
                return st
            if time.monotonic() > end:
                raise LyzrError(f"timeout waiting for {execution_id}")
            time.sleep(interval)

    def resolve_approval(self, approval_id: str, approved: bool, data: Optional[dict] = None) -> dict:
        """approval_id = pending_approval.awakeable_id (equality UNVERIFIED). 409 -> AlreadyResolved."""
        return self._call("POST", f"{self.flow_base}/approvals/{approval_id}/resolve",
                          json={"approved": approved, "data": data or {}})


def _hdr(webhook_secret: Optional[str]) -> dict:
    return {SECRET_HEADER: webhook_secret} if webhook_secret else {}


def parse_agent_output(agent: str, raw: str):
    """Validate raw agent JSON against the agent's schema. Raises pydantic.ValidationError on bad output."""
    model = {"intake": schemas.IntakeFacts, "reach": schemas.ReachOutput, "planner": schemas.PlannerOutput}[agent]
    return model.model_validate_json(raw)
