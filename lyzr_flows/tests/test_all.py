import json
from datetime import datetime, timedelta

import httpx
import pytest
from pydantic import ValidationError

from hissa_lyzr import schemas, specs
from hissa_lyzr.client import LyzrClient, LyzrError, parse_agent_output, sign, verify_signature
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


def test_client_request_shapes():
    seen = []

    def handler(req):
        seen.append((req.method, req.url.path, req.headers.get("x-api-key"), json.loads(req.content or b"{}")))
        return httpx.Response(200, json={"execution_id": "e1", "status": "running", "response": "{}"})

    c = LyzrClient(api_key="k", transport=httpx.MockTransport(handler))
    c.execute_workflow("f1", {"a": 1})
    c.resolve_approval("ap1", True, "ok", "op")
    assert seen[0][:3] == ("POST", "/v3/workflows/execute", "k")
    assert seen[0][3] == {"flow_id": "f1", "input": {"a": 1}}
    assert seen[1][:3] == ("POST", "/v3/approvals/ap1/resolve", "k")
    assert seen[1][3] == {"decision": "approved", "comment": "ok", "resolved_by": "op"}


def test_mock_mode_without_key(monkeypatch):
    monkeypatch.delenv("LYZR_API_KEY", raising=False)
    c = LyzrClient()
    assert not c.live
    ex = c.execute_workflow("hissa-intake", {})
    st = c.poll(ex["execution_id"], interval=0)
    assert st["status"] == "completed"
    out = c.run_agent("hissa-intake", "narrative", schema=schemas.IntakeFacts)
    assert out.members[1].migrated is True
    assert c.resolve_approval("ap-1", False)["status"] == "rejected"
    with pytest.raises(LyzrError):
        c.execute_workflow("nope", {})


def test_webhook_signature():
    body = b'{"x":1}'
    sig = sign("s3cret", body)
    assert verify_signature("s3cret", body, sig) and verify_signature("s3cret", body, "sha256=" + sig)
    assert not verify_signature("s3cret", body + b" ", sig)
    assert not verify_signature("", body, sig) and not verify_signature("s3cret", body, None)


def test_simulation_deterministic_and_positive():
    a, b = simulate(60, seed=1, boots=300), simulate(60, seed=1, boots=300)
    assert a == b
    assert a["ci95"][0] <= a["lift"] <= a["ci95"][1]
    assert a["lift"] > 0
