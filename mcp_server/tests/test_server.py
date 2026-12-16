import httpx
import pytest
from mcp import Client

from hissa_mcp.auth import ApiKeyMiddleware, StaticTokenVerifier
from hissa_mcp.backends import BackendClient, IntakeRegistry
from hissa_mcp.schemas import (FigureOut, GateUnmet, SharesResult, ConsentItem, ConsentStatusResult, PacketResult, StallCodeItem, StallCodesResult,
                               TransitionResult, ValueBandResult)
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
OPEN = SharesResult(case_id="c1", available=True, unmet=[], figures=[
    FigureOut(person_id=k, fraction=v, rules=["R1"]) for k, v in GOOD.items()])
WITHHELD = SharesResult(case_id="c1", available=False, figures=[], unmet=[
    GateUnmet(code="gate_jurisdiction_resolved", reason="r"), GateUnmet(code="gate_identity_linked", reason="r")])


class FakeBackend:
    figure = WITHHELD

    async def gated_figure(self, case_id):
        return self.figure

    async def consent_status(self, case_id):
        return ConsentStatusResult(case_id=case_id, consents=[ConsentItem(person_id="p1", status="granted")])

    async def transition(self, t):
        return TransitionResult(ok=True, case_id=t.case_id, state=t.to_state, version=t.expected_version + 1)

    async def stall_codes(self, case_id):
        return StallCodesResult(case_id=case_id, codes=[StallCodeItem(code="migrant_heir", resolved=False)],
                                route="HISSA_CASE", source="fake")

    async def packet_render(self, case_id):
        return PacketResult(ok=True, kind="e-Hakk (MH)", packet_id="p1", content_sha256="a" * 64,
                            pdf_sha256="b" * 64, family_view_packet_id="p2", family_view_pdf_sha256="c" * 64)


class FakeValuation:
    def band(self, q):
        return ValueBandResult(grade="B", p10=1.0, p50=2.0, p90=3.0, floor=0.5, lender_value=1.0, n_comps=7,
                               pool="village", reasons=["fake"], data_source="synthetic")


@pytest.fixture
def server():
    return build_server(Deps(registry=IntakeRegistry(), backend=FakeBackend(), valuation=FakeValuation()))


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


async def test_compute_shares_withholds_exactly_when_the_backend_withholds(server):
    sc = (await call(server, "compute_shares", {"case_id": "c1"})).structured_content
    assert sc["available"] is False and sc["figures"] == []
    assert [u["code"] for u in sc["unmet"]] == ["gate_jurisdiction_resolved", "gate_identity_linked"]
    assert "1/3" not in str(sc)


async def test_compute_shares_returns_the_figure_only_when_released():
    srv = build_server(Deps(registry=IntakeRegistry(), backend=type("B", (FakeBackend,), {"figure": OPEN})(),
                            valuation=FakeValuation()))
    sc = (await call(srv, "compute_shares", {"case_id": "c1"})).structured_content
    assert sc["available"] is True and {f["person_id"]: f["fraction"] for f in sc["figures"]} == GOOD


async def test_compute_shares_no_longer_accepts_a_stateless_family_case(server):
    assert (await call(server, "compute_shares", {"case": CASE})).is_error


async def test_figure_never_leaks_through_the_http_adapter_when_the_backend_says_withheld():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.method == "GET" and req.url.path == "/cases/c1/gated-figure"
        return httpx.Response(200, json={"available": False, "figures": [
            {"person_id": "w", "fraction": "1/2", "rules": []}], "unmet": [{"code": "gate_x", "reason": "r"}]})

    http = httpx.AsyncClient(base_url="http://backend", transport=httpx.MockTransport(handler))
    srv = build_server(Deps(backend=BackendClient(client=http), valuation=FakeValuation()))
    sc = (await call(srv, "compute_shares", {"case_id": "c1"})).structured_content
    assert sc["available"] is False and sc["figures"] == [] and "1/2" not in str(sc)


async def test_backend_error_is_reported_not_turned_into_a_figure():
    http = httpx.AsyncClient(base_url="http://backend", transport=httpx.MockTransport(
        lambda r: httpx.Response(404, json={"detail": "case not found"})))
    srv = build_server(Deps(backend=BackendClient(client=http), valuation=FakeValuation()))
    sc = (await call(srv, "compute_shares", {"case_id": "c1"})).structured_content
    assert sc["available"] is False and sc["figures"] == [] and sc["error"]["code"] == "http_404"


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


MH_TEXT = """Maharashtra Land Record - 7/12 (Satbara) - SYNTHETIC
District: Pune
Taluka: Haveli
Village: Testgaon
Survey No: 45
Hissa No: 2A
Area: 0.45.50 H.R
Owner: Ramchandra Patil
"""


async def test_registry_lookup_uses_intake(server):
    q = {"state": "MH", "district": "Pune", "taluka": "Haveli", "village": "Testgaon", "survey_no": "45",
         "hissa_no": "2A"}
    none = (await call(server, "registry_lookup", {"query": q})).structured_content
    assert none["status"] == "not_found" and "no document" in none["source"]
    r = (await call(server, "registry_lookup", {"query": {**q, "document_text": MH_TEXT}})).structured_content
    assert r["status"] == "found" and r["owners"] == ["Ramchandra Patil"]
    assert r["verification"] == "UNVERIFIED"  # unsigned text is never VERIFIED
    wrong = (await call(server, "registry_lookup", {"query": {**q, "survey_no": "99", "document_text": MH_TEXT}}))
    assert wrong.structured_content["status"] == "not_found"


async def test_stall_codes_via_backend(server):
    s = (await call(server, "stall_codes", {"case_id": "c1"})).structured_content
    assert s["codes"][0]["code"] == "migrant_heir" and s["route"] == "HISSA_CASE"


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


async def test_packet_render_via_backend(server):
    sc = (await call(server, "packet_render", {"case_id": "c1"})).structured_content
    assert sc["ok"] is True and sc["kind"] == "e-Hakk (MH)" and len(sc["pdf_sha256"]) == 64


async def test_backend_adapters_http_shape():
    """stall_codes -> GET analysis; packet_render -> POST packet; X-API-Key is sent."""
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path, req.headers.get("x-api-key")))
        if req.url.path.endswith("/analysis"):
            return httpx.Response(200, json={"route": "HISSA_CASE", "stall_codes": [{"code": "name_mismatch"}]})
        man = {"content_sha256": "a" * 64, "pdf_sha256": "b" * 64}
        return httpx.Response(201, json={"revenue": {"kind": "Pauti Khate (KA)", "packet_id": "p1", "manifest": man},
                                         "family_view": {"kind": "family_view", "packet_id": "p2", "manifest": man}})

    http = httpx.AsyncClient(base_url="http://backend", transport=httpx.MockTransport(handler),
                             headers={"X-API-Key": "k1"})
    srv = build_server(Deps(backend=BackendClient(client=http), valuation=FakeValuation()))
    assert (await call(srv, "stall_codes", {"case_id": "c1"})).structured_content["codes"][0]["code"] == "name_mismatch"
    assert (await call(srv, "packet_render", {"case_id": "c1"})).structured_content["kind"] == "Pauti Khate (KA)"
    assert seen == [("GET", "/cases/c1/analysis", "k1"), ("POST", "/cases/c1/packet", "k1")]


# ---- check_proposal -------------------------------------------------------------------------
async def test_check_shares_is_rejected_while_the_figure_is_withheld(server):
    sc = (await call(server, "check_proposal", {"proposal": {"kind": "shares", "case_id": "c1", "shares": GOOD}})
          ).structured_content
    assert sc["verdict"] == "rejected" and sc["rule_ids"] == ["gate_jurisdiction_resolved", "gate_identity_linked"]
    assert "1/3" not in str(sc)  # a correct proposal is not confirmed either: no oracle while withheld


async def test_check_shares_accept_and_reject_once_released():
    srv = build_server(Deps(registry=IntakeRegistry(), backend=type("B", (FakeBackend,), {"figure": OPEN})(),
                            valuation=FakeValuation()))
    ok = (await call(srv, "check_proposal", {"proposal": {"kind": "shares", "case_id": "c1", "shares": GOOD}})
          ).structured_content
    assert ok["verdict"] == "accepted"
    bad = (await call(srv, "check_proposal", {"proposal": {"kind": "shares", "case_id": "c1",
                                                           "shares": {"w": "1/2", "s": "1/2", "d": "0"}}})
           ).structured_content
    assert bad["verdict"] == "rejected" and "d" in bad["reason"] and "1/3" not in str(bad)

async def test_check_shares_rejects_a_non_fraction_once_released():
    srv = build_server(Deps(registry=IntakeRegistry(), backend=type("B", (FakeBackend,), {"figure": OPEN})(),
                            valuation=FakeValuation()))
    sc = (await call(srv, "check_proposal", {"proposal": {"kind": "shares", "case_id": "c1",
                                                          "shares": {"w": "lots"}}})).structured_content
    assert sc["verdict"] == "rejected" and "exact fraction" in sc["reason"]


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
