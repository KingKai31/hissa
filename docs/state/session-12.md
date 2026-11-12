# Session 12 — Integration + end-to-end demo case
Status: DONE. Tests: backend 87 (9 new in `tests/test_session12.py`), mcp_server 19, voice 35 — all passing. Demo: `python -m uv run --project backend python scripts/demo_seed.py` (≈10 s).
Last done / Next step: Last done = all 7 task items. Next step = owner review/merge; then see "Owner actions".

## Done
- Dev DB migrated to head (0003); dev operator created; its key is only in `.env` as `DEV_OPERATOR_KEY` (git-ignored). `FIELD_KEY` was empty in `.env`, so a fresh Fernet key was generated into `.env` (dev DB had no encrypted data yet).
- Migration 0003: `persons.migrated/residence` (stall-code inputs, settable by the initiator via PATCH), `outbox.next_attempt_at/last_error`.
- Backend wiring (`app/integration.py`, `assemble.py`, `valuation.py`, `paths.py`, `voice_wiring.py`): `GET /cases/{id}/analysis` (graph issues, stall codes, route, FamilyCase), `POST /cases/{id}/packet` (MH e-Hakk or KA Pauti Khate + family view; stores 2 `packets` rows, audit event), `GET /cases/{id}/lendability`, `/health`, voice router at `/voice/whatsapp/webhook`, stateless `POST /lendability/card[.pdf]`.
- MCP (`mcp_server`, brought in from branch `session-4`, then changed): no mocks left. `registry_lookup` → `hissa_intake` (parse + offline verify of a supplied doc; trust roots from `HISSA_TRUST_ROOTS_DIR`), `stall_codes` → backend `/analysis` (hissa_case), `packet_render` → backend `/packet` (hissa_packets; returns ids + hashes), `consent_status` → backend consents route. Backend calls send `X-API-Key` (`HISSA_BACKEND_KEY`).
- Outbox dispatcher `python -m app.outbox`: `X-Webhook-Secret`, `Idempotency-Key: outbox-<id>`, exponential backoff (5 s … 1 h), 8 attempts then parked; disabled when `LYZR_WEBHOOK_URL` is empty; needs `LYZR_WEBHOOK_SECRET` otherwise.
- Voice: STT `saaras:v4` (WAV), TTS `bulbul:v3` @ 8000 Hz WAV for IVR, `SarvamTTS.for_whatsapp()` = mp3, `bulbul:v4-flash` selectable; `audio.to_wav_16k` (ffmpeg) wired via `WhatsAppHandler(prepare_audio=…)`, skipped with a logged error if ffmpeg is missing; `providers/whatsapp_cloud.py` client.
- `infra/docker-compose.yml` (project `hissa`): `backend` (migrates then serves, :8001), `outbox`, `mcp` (:8000), ports from `.env`, no secrets in the file; `infra/Dockerfile.backend` (image built and backend smoke-tested: /health 200, unsigned webhook 403).
- `scripts/demo_seed.py` + `scripts/synth_doc.py`; PDFs to `data/demo/` (ehakk_packet, family_view, lendability_{red,after_consents,amber,green}). Card: red (mutation not started) → amber (handed over) → green (certified). `tests/test_session12.py::test_end_to_end_demo` runs the same flow on the test DB.

## Owner actions
- Set `MCP_AUTH_TOKEN` (and, for webhooks/WhatsApp, `LYZR_WEBHOOK_URL`, `LYZR_WEBHOOK_SECRET`, `WHATSAPP_*`, `SARVAM_API_KEY`) in `.env` before `docker compose --env-file .env up -d mcp outbox`.
- Back up the generated `FIELD_KEY` in `.env`; losing it makes stored names/phones unreadable.

## Decisions / assumptions
- The land record the rules need (`property_type`, `listed_heirs`, charges…) is read from the latest `7/12|RTC|8-A|ferfar` document's `meta.record`; nothing is guessed. Heir gender is taken from the heir's profile, else from the relation word; unknown → 422 `heir_gender_unknown`.
- Card mapping: mutation RECORDED = case CERTIFIED, PENDING = HANDED_OVER/NOTICE_PERIOD, else NOT_STARTED. `heirs_documented` = every living listed heir has a granted `succession_processing` consent. So "red → green" needs consents AND the mutation reaching CERTIFIED.
- Demo valuation uses synthetic comps relabelled to Akkalkot/Hannur (temp dir, flagged `value_data_source: synthetic`); without it a village not in the data gives ABSTAIN.
- Voice router: if `WHATSAPP_APP_SECRET`/`VERIFY_TOKEN` are unset, random throwaway values are used so the webhook rejects everything. `on_text` only logs receipt (no transcript stored); nothing acts on voice notes yet.


## Open issues
- (Fixed in follow-up) Lender role: `app.cli create-lender`, migration 0004 `api_keys.role`; `GET /cases/{id}/lendability` returns value only to lender keys, operators get the card without value fields; lender keys get 403 on every other endpoint. Session 6 value test restored; its unscoped-GET check only exempts `/health` and `/voice/whatsapp/webhook`. A lender can read any case's card by id (no case-sharing model yet).
- The stateless `POST /lendability/card[.pdf]` router is no longer mounted (it took value inputs unauthenticated).
- Sarvam model/speaker names (`saaras:v4`, `bulbul:v3`, speaker `shubh`, request params) and the WhatsApp Cloud API client are not verified against the live APIs.
- `registry_lookup` has no live registry access; govt trust roots are not bundled.
- MCP `check_proposal` only validates shares/transitions; it does not write anything. Calling `POST /packet` twice stores duplicate packet rows.
- Backend now depends on all sibling packages via `app/paths.py` (sys.path), not installed packages.
- `intake` verification runs pyHanko's own event loop: keep it off async loops (MCP adapter uses a thread).
