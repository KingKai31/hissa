"""Mock Lyzr: an httpx transport replaying recorded responses (recorded/responses.json). Offline, deterministic."""
import json
from pathlib import Path

import httpx

RECORDED = Path(__file__).resolve().parent.parent / "recorded" / "responses.json"


def mock_transport(path: Path = RECORDED) -> httpx.MockTransport:
    rec = json.loads(path.read_text(encoding="utf-8"))
    polls: dict[str, int] = {}
    resolved: set[str] = set()

    def handler(req: httpx.Request) -> httpx.Response:
        host, p = req.url.host, req.url.path
        body = json.loads(req.content) if req.content else {}
        if host == "agent-prod.studio.lyzr.ai":
            if req.method == "POST" and p == "/v3/inference/chat/":
                r = rec["agents"].get(body.get("agent_id"))
                return httpx.Response(200, json={"response": json.dumps(r)}) if r else httpx.Response(404)
            if req.method == "POST" and p == "/v3/agents/":
                return httpx.Response(200, json={"agent_id": "mock-" + body["name"]})
        if host == "inference.studio.lyzr.ai":
            if req.method == "POST" and p == "/api/workflows/execute":
                if body.get("workflow_id") not in rec["flows"] or not isinstance(body.get("input"), list):
                    return httpx.Response(404)
                return httpx.Response(202, json={"execution_id": "ex-" + body["workflow_id"], "status": "running"})
            if req.method == "GET" and p.startswith("/api/executions/"):
                eid = p.rsplit("/", 1)[1]
                polls[eid] = polls.get(eid, 0) + 1
                if polls[eid] < 2:
                    return httpx.Response(200, json={"execution_id": eid, "status": "running"})
                out = rec["flows"][eid.removeprefix("ex-")]
                return httpx.Response(200, json={"execution_id": eid, **out})
            if req.method == "POST" and p.startswith("/api/approvals/") and p.endswith("/resolve"):
                aid = p.split("/")[3]
                if aid in resolved:
                    return httpx.Response(409, json={"error": "already resolved"})
                resolved.add(aid)
                return httpx.Response(200, json={"approval_id": aid, "approved": body["approved"]})
        return httpx.Response(404)

    return httpx.MockTransport(handler)
