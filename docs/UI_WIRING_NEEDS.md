# Front end wiring status

Front end reads through `frontend/src/api/adapter.ts` only. Base URL: `VITE_API_BASE_URL` (see `frontend/.env.example`).
Wire shapes read: `{error: {code, reason, rests_on, resolving_document, correlation_id}}` (lifecycle routes, 500) and legacy `{detail: {code, message}}`.

Live: case list (`GET /cases`), overview (`GET /cases/{id}/lifecycle` + `GET /cases/{id}` for the parcel), advance, withdraw, refer, pack screen (`GET /cases/{id}/lifecycle/pack`, route `/cases/{id}/packet`).

Still static or inert, endpoint needed:
- Sign-in: `POST /auth/login` (none needed: the operator key field is sent as `X-API-Key` and checked with `GET /cases`).
- Documents: list, verify, extract, proposals. Defects: list, dispositions.
- Overview: deceased name and death date (shown "not recorded"); checks run/not run; parcel declaration; the BLOCKED_* codes (old vocabulary, never set).
- Documents and defects links from a real case lead to "not found": those routes only know the seed case.
- Gated figure has no screen.

Note: the lifecycle contract was read from branch `s-api-core` (commit 9488b9c); it was not yet on `origin/main` when this was written.

## Known gap: server-worded text stays English

Accepted for now. Translating it needs backend i18n. The front end shows these wire fields as sent:

| Response | Fields |
|---|---|
| Refusal (error body; lifecycle `held`, `next_step.refusal`, `deaths[].refusals[]`; pack `lifecycle.held`) | `reason` (or legacy `message`), `detail`, `rests_on`, `resolving_document` |
| Lifecycle and pack `open_suspends[]` | `reason`, `blocks[]` |
| Lifecycle and pack `blocked_actions[]` | each entry |
| Lifecycle `terminal_reason` | whole value (may be text a person typed) |
| `GET /cases/{id}/lifecycle/pack`, `pack` | `evidence_card[]`, `mutation_banner.title`, `mutation_banner.body`, `mutation_banner.quotes[].source`, `mutation_banner.quotes[].text`, `negative_searches[]`, `record_check`, `standing_notes[]`, `note` |

`rests_on` and `quotes[]` are quoted law: they need a sourced text in each language, not a fresh translation. Seed data (documents, defects) and machine codes also stay as they are.

## Known limit: banned-word linter

`backend/ci/banned_words.py` matches English words only, so a pass says nothing about the meaning of the Kannada or Marathi strings. A native-speaker reading of `kn.ts` and `mr.ts` is outstanding (owner).
