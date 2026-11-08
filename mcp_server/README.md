# mcp_server - `hissa_mcp`: MCP server (official `mcp==2.3.0`, MCPServer, streamable-http at `/mcp`)
Tools (9): compute_shares, state_rules, value_band, registry_lookup (mock), stall_codes (mock), consent_status, case_transition, packet_render (stub), check_proposal. Rules engine decides; LLM output is validated, never trusted.
- Setup: `python -m uv venv .venv && python -m uv pip install --python .venv/Scripts/python.exe -e . pytest pytest-asyncio`
- Test: `.venv/Scripts/python.exe -m pytest` (imports `../rules`, `../valuation` read-only)
- Run: `MCP_AUTH_TOKEN=<secret> HISSA_BACKEND_URL=http://127.0.0.1:8001 .venv/Scripts/python.exe -m hissa_mcp.server` (port `MCP_PORT`, default 8000)
- Auth: `Authorization: Bearer <MCP_AUTH_TOKEN>` or `x-api-key: <MCP_AUTH_TOKEN>`; else 401. Refuses to start without the token.
- Lyzr needs a public HTTPS URL. Dev: `cloudflared tunnel --url http://127.0.0.1:8000`, then set
  `MCP_PUBLIC_URL=https://<name>.trycloudflare.com` and restart; give Lyzr `<url>/mcp` + the token (API-key mode).
- value_band uses `data/raw/{guidance,comps}.csv` (`HISSA_RAW_DIR`) if present, else synthetic data (flagged `data_source`).
- Logs: tool name + outcome only; no inputs/outputs.

## Session 12: real adapters (no mocks)
- `registry_lookup` -> `hissa_intake` (parse + offline verify of a supplied `document_text`/`document_b64`; govt trust roots from `HISSA_TRUST_ROOTS_DIR`, else signed PDFs stay unverified).
- `stall_codes` -> backend `GET /cases/{id}/analysis` (hissa_case); `packet_render` -> backend `POST /cases/{id}/packet` (hissa_packets; returns ids + hashes); `consent_status` -> backend consents route.
- Backend calls send `X-API-Key: $HISSA_BACKEND_KEY` (an operator key); base URL `HISSA_BACKEND_URL`.
