"""Mock Lyzr: an httpx transport replaying recorded responses (recorded/responses.json). Offline, deterministic."""
import json
from pathlib import Path

import httpx

RECORDED = Path(__file__).resolve().parent.parent / "recorded" / "responses.json"


def mock_transport(path: Path = RECORDED) -> httpx.MockTransport:
    rec = json.loads(path.read_text(encoding="utf-8"))
    polls: dict[str, int] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        p = req.url.path.removeprefix("/v3")
        body = json.loads(req.content) if req.content else {}
        if req.method == "POST" and p == "/inference/chat/":
            r = rec["agents"].get(body.get("agent_id"))
            return httpx.Response(200, json={"response": json.dumps(r)}) if r else httpx.Response(404)
        if req.method == "POST" and p == "/workflows/execute":
            if body.get("flow_id") not in rec["flows"]:
                return httpx.Response(404)
            return httpx.Response(200, json={"execution_id": "ex-" + body["flow_id"], "status": "running"})
        if req.method == "GET" and p.startswith("/workflows/executions/"):
            eid = p.rsplit("/", 1)[1]
            polls[eid] = polls.get(eid, 0) + 1
            if polls[eid] < 2:
                return httpx.Response(200, json={"execution_id": eid, "status": "running"})
            return httpx.Response(200, json={"execution_id": eid, "status": "completed",
                                             "output": rec["flows"][eid.removeprefix("ex-")]})
        if req.method == "POST" and p.startswith("/approvals/") and p.endswith("/resolve"):
            return httpx.Response(200, json={"approval_id": p.split("/")[2], "status": body["decision"]})
        if req.method == "POST" and p == "/agents/":
            return httpx.Response(200, json={"agent_id": "mock-" + body["name"]})
        return httpx.Response(404)

    return httpx.MockTransport(handler)
