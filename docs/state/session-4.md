# Session 4 — MCP server
Status: DONE. Last done: `mcp_server/hissa_mcp` (9 tools, bearer + x-api-key auth, check_proposal), 17 tests passing. Next step: none.

## Notes / open issues
- Pinned `mcp==2.3.0`; streamable-http at `/mcp`. Run tests from `mcp_server/` (imports `../rules`, `../valuation` via pytest pythonpath; backend state machine loaded read-only by file path so transitions have one source of truth).
- `consent_status` targets `GET /cases/{id}/consents`, which the Session 1 backend does not expose yet (only cases, transitions, events). Mocked in tests; needs a backend route.
- `registry_lookup` (Session 7) and `stall_codes` (Session 3) are mocks behind Protocols in `hissa_mcp/backends.py`.
- `value_band` uses `data/raw/{guidance,comps}.csv` if present, else synthetic data (output field `data_source`).
- `packet_render` returns typed `not_implemented`.
- `check_proposal`: shares (exact-fraction match against `hissa_rules`; UNDETERMINED cases reject any numbers) and case transitions (backend state machine + guards). Returns `{verdict, reason, rule_ids}`.
- Public URL for Lyzr: tunnel (cloudflared) + `MCP_PUBLIC_URL`; Lyzr API-key mode sends `x-api-key` = `MCP_AUTH_TOKEN`. Not tested against live Lyzr.
