# Front end wiring: backend needs

Front end reads through `frontend/src/api/adapter.ts` only. Base URL: `VITE_API_BASE_URL` (see `frontend/.env.example`).

Live: case overview (`GET /cases/{id}`: state, parcel). Refusal and suspend rendering is wired for any read.

Static, endpoint needed:
- Sign-in: `POST /auth/login` (sign-in sends the password field as `X-API-Key` for now).
- Case list: `GET /cases`.
- Overview: death date and deceased name on the case response; allowed transitions with guard state; checks run/not run; `open_suspends` (kind, reason, rests_on, blocks); block code. State names differ from the front end stepper (backend `INTAKE`, `PACKET_READY`...; front end `INTAKE_IN_PROGRESS`...): one vocabulary needed.
- Documents: `GET /cases/{id}/documents`, verify, extract and proposal endpoints; document upload response shape differs from the screen model.
- Defects: `GET /cases/{id}/defects`, `POST` disposition.
- Refusal wire shape: `{detail: {code, reason, rests_on, resolving_document}}` on 409/422. Current handler sends `{code, message}` only, so the provision shows as "not named".
- CORS: backend has no CORS middleware; browser calls from another origin fail.
- Write actions (transition, stop, declare parcel, run checks) are inert in the overview until their endpoints are mapped.
- Pack and gated-figure endpoints exist (`/pack`, `/gated-figure`) but no screen exists for them.
