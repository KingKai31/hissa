# Backend (FastAPI + Postgres)
Needs Python 3.11, uv (`pip install --user uv`, then `python -m uv ...`), Docker, and root `.env`
(DATABASE_URL, POSTGRES_*, FIELD_KEY).
- DB: `docker compose -f infra/docker-compose.yml --env-file .env up -d` (host port 5433)
- Field key: `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"` -> `FIELD_KEY=` in .env
- Install: `cd backend && uv sync`
- Migrate: `uv run alembic upgrade head`
- Server: `uv run uvicorn app.main:app --reload`
- Tests: `uv run pytest` (uses/creates DB `hissa_test` on the same server; own throwaway FIELD_KEY)
- API: POST /cases, GET /cases/{id}, POST /cases/{id}/transitions, GET /cases/{id}/events
- Transitions: 409 stale expected_version; 422 invalid/guard/idempotency-key reuse; same key replays the original result.

## Session 6: consent, women-heir protections, security
- Auth: header `X-API-Key` (hashed in `api_keys`). Create an operator: `uv run python -m app.cli create-operator "<name>"`. Rate limit: `RATE_LIMIT_PER_MIN` (default 120, in-process).
- RLS: migration 0002 adds role `hissa_app`; each request runs `SET LOCAL ROLE hissa_app` + `app.operator_id`. Needs a DB user that can SET ROLE (the compose superuser can).
- Endpoints: persons (POST/GET/PATCH, PUT /profile for the heir's own flow), relations, documents (metadata+sha256), notices (+acknowledge), consents (POST, /confirm, /revoke, GET), GET /metrics/women-retention.
- Women heirs: notice/consent via `sakhi`/`in_person` only; default `keep_share`; `safe_word` refusal; one-time confirmation token (PINs rejected); release/sale => 30-day cool-off + `dlsa_flag`; `fee_eligible=false` once a woman's release/sale is granted.
