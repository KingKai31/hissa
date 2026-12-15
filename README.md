# Hissa

Evidence system for land inheritance in India: assembles the evidence for an inheritance, states what it does and
does not establish, and refuses by name where the law is unsettled or the evidence contradicts itself. It does not
compute shares by default.

Folders: backend/ (FastAPI, case state machine, layered core) | rules/ | mcp_server/ | lyzr_flows/ | voice/ |
valuation/ | eval/ | data/ (raw is git-ignored) | infra/ | docs/ | frontend/. Design: ARCHITECTURE.md. Decisions: docs/adr/.
Session rules: CLAUDE.md. Plan: docs/PLAN.md. Status: docs/STATE.md.

## From clone to passing tests

Needs Python 3.11, [uv](https://docs.astral.sh/uv/) (`pip install --user uv`), and Docker for Postgres 16.

1. Configure. Copy `.env.example` to `.env` (git-ignored) and fill every key:
   - `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`: any local values.
   - `DATABASE_URL`: `postgresql+psycopg://<user>:<password>@localhost:5433/<db>`.
   - `FIELD_KEY`: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
   - `HISSA_ENV=local`, `HISSA_DEBUG=false` (`true` is accepted only with `HISSA_ENV=local`).
2. Start Postgres (host port 5433): `docker compose --env-file .env -f infra/docker-compose.yml up -d db`
3. Install: `cd backend && uv sync --frozen`
4. Test: `uv run pytest tests -q` (creates `hissa_test` and `hissa_migration_test` on the same server, runs migrations itself).
5. Run the gates locally, from `backend/`:
   - `uv run ruff check .` and `uv run mypy` and `uv run lint-imports`
   - `uv run python ci/check_schema_names.py` (no `share` or `estate` as a schema name)
   - `uv run python ci/banned_words.py` (banned words in claimant-facing strings, banned phrases in any string; to add a justified exception append `file :: exact string :: reason` to `ci/banned_words_allowlist.txt`, it passes only that exact string and a stale entry fails)

Migrate a dev database: `uv run alembic upgrade head`. Serve: `uv run uvicorn app.main:app --reload`. The server refuses to
start if a required setting is missing or malformed. CI: `.github/workflows/ci.yml`. Branch protection: docs/BRANCH_PROTECTION.md.
