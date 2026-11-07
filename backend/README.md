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
