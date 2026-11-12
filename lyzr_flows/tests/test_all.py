import json
from datetime import datetime, timedelta

import httpx
import pytest
from pydantic import ValidationError

from hissa_lyzr import schemas, specs
from hissa_lyzr.client import AlreadyResolved, LyzrClient, LyzrError, check_webhook_secret, parse_agent_output
from hissa_lyzr.mock import RECORDED
from hissa_lyzr.policy import HeirState, apply_constraints, is_compliant
from hissa_lyzr.schemas import Channel, NudgeProposal
from hissa_lyzr.simulate import simulate

REC = json.loads(RECORDED.read_text(encoding="utf-8"))
T = datetime(2026, 1, 5, 10, 0)


def test_specs_load_and_prompts():
    ags = specs.all_agents()
    assert set(ags) == {"intake", "reach", "planner"}
    assert set(specs.all_flows()) == {"intake", "heir_event", "daily_nudge", "packet_approval"}
    with pytest.raises(ValueError):
        specs.validate_agent({"name": "x", "system_prompt": "hi", "mcp_tools": ["stall_codes"], "output_schema": "IntakeFacts"})


def test_recorded_outputs_validate():
    for key, name in [("hissa-intake", "intake"), ("hissa-reach", "reach"), ("hissa-case-planner", "planner")]:
        parse_agent_output(name, json.dumps(REC["agents"][key]))


@pytest.mark.parametrize("raw", [
    '{"members": [], "extra": 1}',
    '{"members": [{"id": "a", "name": "n", "relation": "son", "gender": "X"}]}',
    '{"language": "hi"}',
])
def test_intake_rejects_bad(raw):
    with pytest.raises(ValidationError):
        parse_agent_output("intake", raw)


def test_reach_rejects_shares_and_bad_step():
    good = dict(REC["agents"]["hissa-reach"])
    bad = json.loads(json.dumps(good))
    bad["notices"][0]["text"] = "Your share is 50%"
    with pytest.raises(ValidationError):
        parse_agent_output("reach", json.dumps(bad))
    bad2 = dict(good, next_step="partition_now")
    with pytest.raises(ValidationError):
        parse_agent_output("reach", json.dumps(bad2))


def P(ch, when=T):
    return NudgeProposal(heir_id="h", when=when, channel=ch)


def test_female_channel_override():
    for ch in (Channel.SMS, Channel.WHATSAPP, Channel.IVR_CALL):
        plan = apply_constraints(P(ch), HeirState("h", "F"), T)
        assert plan.channel == Channel.SAKHI and "female_channel" in plan.overrides
    assert apply_constraints(P(Channel.IN_PERSON), HeirState("h", "F"), T).overrides == []


def test_no_cold_call():
    assert apply_constraints(P(Channel.IVR_CALL), HeirState("h", "M"), T).channel == Channel.SMS
    assert apply_constraints(P(Channel.IVR_CALL), HeirState("h", "M", call_consent=True), T).channel == Channel.IVR_CALL


def test_min_gap_and_quiet_hours():
    h = HeirState("h", "M", last_nudge=T)
    plan = apply_constraints(P(Channel.SMS, T + timedelta(days=1)), h, T)
    assert plan.when == T + timedelta(days=3) and "min_gap" in plan.overrides
    night = apply_constraints(P(Channel.SMS, T.replace(hour=22)), HeirState("h", "M"), T)
    assert night.when == datetime(2026, 1, 6, 8, 0)
    early = apply_constraints(P(Channel.SMS, T.replace(hour=3)), HeirState("h", "M"), T.replace(hour=0))
    assert early.when.hour == 8


def test_constraints_always_compliant():
    for g in "MF":
        for ch in Channel:
            for hr in range(24):
                for last in (None, T - timedelta(days=1), T - timedelta(days=5)):
                    h = HeirState("h", g, False, last)
                    assert is_compliant(apply_constraints(P(ch, T.replace(hour=hr)), h, T), h)


def _capture(responses=None):
    seen = []

    def handler(req):
        seen.append((req.method, str(req.url), dict(req.headers), json.loads(req.content or b"{}")))
        code = (responses or {}).get(len(seen), 200)
        return httpx.Response(code, json={"execution_id": "e1", "status": "running", "response": "{}", "agent_id": "a1"})
    return seen, handler


def test_client_request_shapes():
    seen, h = _capture()
    c = LyzrClient(api_key="k", transport=httpx.MockTransport(h))
    c.create_agent(specs.load_agent("intake"))
    c.run_agent("a1", "hi", session_id="case-1", system_prompt_variables={"x": "y"})
    c.execute_workflow("w1", {"a": 1}, webhook_secret="s")
    c.execution("e1")
    c.resolve_approval("ap1", True, {"note": "ok"})
    urls = [(m, u) for m, u, _, _ in seen]
    assert urls == [("POST", "https://agent-prod.studio.lyzr.ai/v3/agents/"),
                    ("POST", "https://agent-prod.studio.lyzr.ai/v3/inference/chat/"),
                    ("POST", "https://inference.studio.lyzr.ai/api/workflows/execute"),
                    ("GET", "https://inference.studio.lyzr.ai/api/executions/e1"),
                    ("POST", "https://inference.studio.lyzr.ai/api/approvals/ap1/resolve")]
    assert all(hd["x-api-key"] == "k" for _, _, hd, _ in seen)
    assert seen[1][3] == {"user_id": "hissa", "agent_id": "a1", "session_id": "case-1", "message": "hi",
                          "system_prompt_variables": {"x": "y"}}
    assert seen[2][3] == {"workflow_id": "w1", "input": [{"a": 1}]}
    assert seen[2][2]["x-webhook-secret"] == "s"
    assert seen[4][3] == {"approved": True, "data": {"note": "ok"}}


def test_errors_and_retry():
    seen, h = _capture({1: 401})
    with pytest.raises(LyzrError) as e:
        LyzrClient(api_key="bad", transport=httpx.MockTransport(h)).execution("e")
    assert e.value.status == 401
    seen, h = _capture({1: 503, 2: 503})
    LyzrClient(api_key="k", transport=httpx.MockTransport(h), backoff=0).execution("e")
    assert len(seen) == 3  # two 503s retried, then success
    seen, h = _capture({1: 503, 2: 503, 3: 503})
    with pytest.raises(LyzrError):
        LyzrClient(api_key="k", transport=httpx.MockTransport(h), backoff=0).execution("e")
    seen, h = _capture({1: 409})
    with pytest.raises(AlreadyResolved):
        LyzrClient(api_key="k", transport=httpx.MockTransport(h)).resolve_approval("a", True)


def test_mock_mode_without_key(monkeypatch):
    monkeypatch.delenv("LYZR_API_KEY", raising=False)
    c = LyzrClient()
    assert not c.live
    ex = c.execute_workflow("hissa-intake", {})
    assert c.poll(ex["execution_id"], interval=0)["status"] == "completed"
    out = c.run_agent("hissa-intake", "narrative", session_id="s1", schema=schemas.IntakeFacts)
    assert out.members[1].migrated is True
    ex = c.execute_workflow("hissa-packet-approval", {})
    st = c.poll(ex["execution_id"], interval=0)
    assert st["status"] == "paused"
    aid = st["pending_approval"]["awakeable_id"]
    assert c.resolve_approval(aid, False)["approved"] is False
    with pytest.raises(AlreadyResolved):
        c.resolve_approval(aid, True)
    with pytest.raises(LyzrError):
        c.execute_workflow("nope", {})


def test_webhook_secret():
    assert check_webhook_secret("s3cret", "s3cret")
    assert not check_webhook_secret("s3cret", "other")
    assert not check_webhook_secret("", "") and not check_webhook_secret("s3cret", None)


def test_simulation_deterministic_and_positive():
    a, b = simulate(60, seed=1, boots=300), simulate(60, seed=1, boots=300)
    assert a == b
    assert a["ci95"][0] <= a["lift"] <= a["ci95"][1]
    assert a["lift"] > 0
