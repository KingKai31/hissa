# Build the SuperFlows in Lyzr Studio

Lyzr documents no SuperFlow-creation API. Build each flow by hand from `flows/*.yaml`; the Python client only *executes* them. Menu names below are UNVERIFIED and may differ in your Studio version.

**Public URLs only:** every URL a flow calls (backend, MCP) must be public; localhost does not work. Run a public tunnel for `mcp_server` and the backend and use those URLs below. Each flow has exactly one trigger (Manual | Webhook | File Upload | Schedule).

## One-time
1. Lyzr Studio -> Agents -> Create Agent, three times, pasting `system_prompt` and `model`/`temperature` from `agents/intake.yaml`, `reach.yaml`, `planner.yaml`. Enable JSON output with the matching schema (`hissa_lyzr/schemas.py`).
2. Studio -> Tools -> Add MCP: public URL of `mcp_server` with API-key or OAuth auth; then attach it to each agent; enable build_case, check_proposal, stall_codes, compute_shares.
3. Settings -> Environment: set `PUBLIC_BACKEND_URL` (public tunnel URL). Note the API key into `LYZR_API_KEY` (local env only).

## Flow (a) hissa-intake
1. SuperFlows -> New -> name `hissa-intake`. Trigger node: Webhook. Copy its URL; set a secret (store as `LYZR_WEBHOOK_SECRET`); callers POST with header `X-Webhook-Secret`, and the body must match the trigger schema.
2. Add Agent node `extract` -> agent hissa-intake, input = `trigger.body.narrative`.
3. Add MCP Tool node `validate` -> check_proposal, input = `extract.output`.
4. Add Condition node: `validate.output.ok == true`.
5. True branch: HTTP node POST `{PUBLIC_BACKEND_URL}/cases/{case_id}/transition` body `{to:"INTAKE_DONE", facts}`. False branch: same URL, body `{to:"NEEDS_INFO", issues}`.
6. Save -> Publish. Copy the workflow id into `LYZR_FLOW_INTAKE`.

## Flow (b) hissa-heir-event
1. New SuperFlow, Webhook trigger (same secret). Add Branch/Switch node on `trigger.body.event_type`.
2. Add branches consent_given, consent_refused, no_response, doc_uploaded, plus Default; attach the HTTP/Agent node of each as in `flows/heir_event.yaml`.
3. Publish; copy id to `LYZR_FLOW_HEIR_EVENT`.

## Flow (c) hissa-daily-nudge
1. New SuperFlow, trigger: Schedule, cron `0 8 * * *`, timezone Asia/Kolkata.
2. HTTP GET `{PUBLIC_BACKEND_URL}/heirs/pending-consent`.
3. Loop node over `pending.output.heirs`. Inside: Agent hissa-reach -> HTTP POST `/nudges/constrain` -> Condition `allowed == true` -> HTTP POST `/nudges/send`.
4. Publish; copy id to `LYZR_FLOW_DAILY_NUDGE`.

## Flow (d) hissa-packet-approval
1. New SuperFlow, Webhook trigger. HTTP POST `/cases/{case_id}/packet`.
2. Add Parallel node with two branches: (1) Wait for Approval, assignee = operator; (2) Wait/Delay 72h. Join = first completed.
3. Branch on winner: approval -> Condition decision == approved -> POST transition PACKET_APPROVED else NEEDS_INFO; deadline -> POST `/cases/{case_id}/escalate`.
4. Publish; copy id to `LYZR_FLOW_PACKET_APPROVAL`. Poll `GET /executions/{id}`: status `paused` carries `pending_approval{awakeable_id, node}`; resolve with `LyzrClient.resolve_approval(awakeable_id, approved)` (id == awakeable_id is UNVERIFIED; 409 = already resolved).
