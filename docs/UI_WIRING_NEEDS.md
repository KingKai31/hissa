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

## sign-in strings needing Kannada and Marathi

Hardcoded English in `frontend/src/app/sign-in.tsx`. Add these keys to en/kn/mr and replace the literals with `t()`.

| Key | English |
|---|---|
| `signin.operatorKey` | Operator key |
| `signin.missingFields` | Enter a username and an operator key. |
| `signin.keyRejected` | Operator key rejected. Check that the whole key was pasted and has not been revoked. |
| `signin.notOperatorKey` | This key is not an operator key. |
| `signin.rateLimited` | Too many requests with this key. Wait a minute and try again. |
| `signin.unreachable` | The server cannot be reached. The key was not checked. |
| `signin.notConfigured` | This site has no server address configured. The key was not checked. |
| `signin.checkFailed` | The server could not check the key. Try again. |
