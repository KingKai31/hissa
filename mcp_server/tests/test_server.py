import httpx
import pytest
from mcp import Client

from hissa_mcp.auth import ApiKeyMiddleware, StaticTokenVerifier
from hissa_mcp.backends import BackendClient, MockRegistry, MockStallCodes
from hissa_mcp.schemas import ConsentItem, ConsentStatusResult, TransitionResult, ValueBandResult
from hissa_mcp.server import Deps, build_app, build_server

TOOLS = {"compute_shares", "state_rules", "value_band", "registry_lookup", "stall_codes",
         "consent_status", "case_transition", "packet_render", "check_proposal"}

CASE = {
    "state": "MH",
    "deceased": {"id": "owner", "gender": "M", "death_date": "2020-01-01", "personal_law": "HINDU",
                 "spouse_ids": ["w"], "child_ids": ["s", "d"]},
    "property_type": "separate",
    "persons": [
        {"id": "w", "gender": "F", "alive": True, "spouse_ids": ["owner"]},
        {"id": "s", "gender": "M", "alive": True, "parent_ids": ["owner"]},
        {"id": "d", "gender": "F", "alive": True, "parent_ids": ["owner"]},
    ],
}
GOOD = {"w": "1/3", "s": "1/3", "d": "1/3"}


class FakeBackend:
    async def consent_status(self, case_id):
        return ConsentStatusResult(case_id=case_id, consents=[ConsentItem(person_id="p1", status="granted")])

    async def transition(self, t):
        return TransitionResult(ok=True, case_id=t.case_id, state=t.to_state, version=t.expected_version + 1)


class FakeValuation:
    def band(self, q):
        return ValueBandResult(grade="B", p10=1.0, p50=2.0, p90=3.0, floor=0.5, lender_value=1.0, n_comps=7,
                               pool="village", reasons=["fake"], data_source="synthetic")


@pytest.fixture
def server():
    return build_server(Deps(registry=MockRegistry(), stall=MockStallCodes(), backend=FakeBackend(),
                             valuation=FakeValuation()))


async def call(server, name, args):
    async with Client(server) as c:
        r = await c.call_tool(name, args)
    return r


async def test_tool_schemas(server):
    async with Client(server) as c:
        tools = (await c.list_tools()).tools
    assert {t.name for t in tools} == TOOLS and len(tools) <= 10
    for t in tools:
        assert t.input_schema.get("type") == "object"
        assert t.output_schema, t.name  # typed output schema on every tool
        assert t.description


async def test_compute_shares(server):
    r = await call(server, "compute_shares", {"case": CASE})
    sc = r.structured_content
    assert sc["status"] == "COMPUTED"
    assert {s["person_id"]: s["share"] for s in sc["shares"]} == GOOD


async def test_compute_shares_rejects_bad_input(server):
    r = await call(server, "compute_shares", {"case": {**CASE, "bogus": 1}})
    assert r.is_error


async def test_state_rules(server):
    r = await call(server, "state_rules", {"state": "KA"})
    sc = r.structured_content
    assert [x["id"] for x in sc["state_specific"]] == ["STATE_AMEND_KA_1994"]
    assert sc["common"] and all(x["citation"] for x in sc["common"])
    assert (await call(server, "state_rules", {"state": "TN"})).is_error


async def test_value_band_mocked(server):
    r = await call(server, "value_band", {"query": {"state": "MH", "taluka": "t", "village": "v",
                                                    "area_ha": 1.0, "irrigated": False}})
    assert r.structured_content["grade"] == "B"
    bad = await call(server, "value_band", {"query": {"state": "MH", "taluka": "t", "village": "v",
                                                      "area_ha": -1, "irrigated": False}})
    assert bad.is_error


def test_value_band_real_model():
    from hissa_mcp.backends import ValuationProvider
    from hissa_mcp.schemas import ValueBandInput
    p = ValuationProvider()
    out = p.band(ValueBandInput(state="MH", taluka="mh-taluka-0", village="mh-taluka-0-v0", area_ha=1.0,
                                irrigated=False))
    assert out.grade in {"A", "B", "C", "ABSTAIN"} and out.data_source in {"synthetic", "real"}


async def test_registry_and_stall_mocks(server):
    q = {"state": "MH", "district": "d", "taluka": "t", "village": "v", "survey_no": "1", "hissa_no": "2"}
    assert (await call(server, "registry_lookup", {"query": q})).structured_content["status"] == "mock"
    s = (await call(server, "stall_codes", {"case_id": "c1"})).structured_content
    assert s["codes"] == [] and s["source"].startswith("mock")


async def test_backend_tools_mocked(server):
    cs = (await call(server, "consent_status", {"case_id": "c1"})).structured_content
    assert cs["consents"][0]["status"] == "granted"
    t = (await call(server, "case_transition", {"request": {
        "case_id": "c1", "to_state": "INTAKE", "idempotency_key": "k", "expected_version": 0}})).structured_content
    assert t["ok"] and t["state"] == "INTAKE" and t["version"] == 1
    bad = await call(server, "case_transition", {"request": {
        "case_id": "c1", "to_state": "NOPE", "idempotency_key": "k", "expected_version": 0}})
    assert bad.is_error


async def test_backend_http_client_errors():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/transitions"):
            return httpx.Response(422, json={"detail": {"code": "guard_failed", "message": "parcel required"}})
        return httpx.Response(200, json=[{"person_id": "p1", "status": "pending", "channel": None}])

    http = httpx.AsyncClient(base_url="http://backend", transport=httpx.MockTransport(handler))
    srv = build_server(Deps(backend=BackendClient(client=http), valuation=FakeValuation()))
    t = (await call(srv, "case_transition", {"request": {
        "case_id": "c1", "to_state": "INTAKE", "idempotency_key": "k", "expected_version": 0}})).structured_content
    assert not t["ok"] and t["error"]["code"] == "guard_failed"
    assert (await call(srv, "consent_status", {"case_id": "c1"})).structured_content["consents"][0]["status"] == "pending"


async def test_packet_render_not_implemented(server):
    sc = (await call(server, "packet_render", {"case_id": "c1"})).structured_content
    assert sc["ok"] is False and sc["error"]["code"] == "not_implemented"


# ---- check_proposal -------------------------------------------------------------------------
async def test_check_shares_accept(server):
    r = await call(server, "check_proposal", {"proposal": {"kind": "shares", "case": CASE, "shares": GOOD}})
    sc = r.structured_content
    assert sc["verdict"] == "accepted" and sc["rule_ids"]


async def test_check_shares_reject_wrong_numbers(server):
    bad = {"w": "1/2", "s": "1/2", "d": "0"}  # LLM wrongly excludes the daughter
    sc = (await call(server, "check_proposal", {"proposal": {"kind": "shares", "case": CASE, "shares": bad}})
          ).structured_content
    assert sc["verdict"] == "rejected" and "d" in sc["reason"] and sc["rule_ids"]


async def test_check_shares_reject_non_fraction_and_undetermined(server):
    sc = (await call(server, "check_proposal", {"proposal": {"kind": "shares", "case": CASE,
                                                              "shares": {"w": "lots"}}})).structured_content
    assert sc["verdict"] == "rejected"
    will = {**CASE, "flags": {"will_exists": True}}
    sc = (await call(server, "check_proposal", {"proposal": {"kind": "shares", "case": will, "shares": GOOD}})
          ).structured_content
    assert sc["verdict"] == "rejected" and "WILL_EXISTS" in sc["rule_ids"]


async def test_check_transition(server):
    ok = {"kind": "transition", "from_state": "DRAFT", "to_state": "INTAKE", "facts": {"has_parcel": True}}
    assert (await call(server, "check_proposal", {"proposal": ok})).structured_content["verdict"] == "accepted"
    skip = {"kind": "transition", "from_state": "DRAFT", "to_state": "CERTIFIED"}
    sc = (await call(server, "check_proposal", {"proposal": skip})).structured_content
    assert sc["verdict"] == "rejected" and sc["rule_ids"] == ["STATE_MACHINE:invalid_transition"]
    guard = {"kind": "transition", "from_state": "DRAFT", "to_state": "INTAKE"}
    sc = (await call(server, "check_proposal", {"proposal": guard})).structured_content
    assert sc["verdict"] == "rejected" and sc["rule_ids"] == ["STATE_MACHINE:guard_failed"]


# ---- auth -----------------------------------------------------------------------------------
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "t", "version": "0"}}}
HDR = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "s3cret")
    return build_app(Deps(backend=FakeBackend(), valuation=FakeValuation()))


async def post(app, headers):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000") as c:
        return await c.post("/mcp", json=INIT, headers={**HDR, **headers})


async def test_auth_required(app):
    assert (await post(app, {})).status_code == 401
    assert (await post(app, {"Authorization": "Bearer wrong"})).status_code == 401
    assert (await post(app, {"x-api-key": "wrong"})).status_code == 401


async def test_auth_accepts_bearer_and_api_key(app):
    async with app.app.router.lifespan_context(app.app):
        assert (await post(app, {"Authorization": "Bearer s3cret"})).status_code == 200
        assert (await post(app, {"x-api-key": "s3cret"})).status_code == 200


def test_refuses_to_start_without_secret(monkeypatch):
    monkeypatch.delenv("MCP_AUTH_TOKEN", raising=False)
    with pytest.raises(RuntimeError):
        build_app()
    with pytest.raises(ValueError):
        StaticTokenVerifier("")
