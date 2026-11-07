# STATE

## Last completed step
Session 1 done (2026-11-07): schema + case state machine; Postgres fixed (port 5433, container hissa-db); uv via `python -m uv`.

## Next step
Session 2

## Session log
- 2026-11-06 | Setup | Created folder structure, .gitignore, .env.example, infra/docker-compose.yml, README.md, CLAUDE.md, docs/*, setup.ps1 | Files: all new | Open: tool check, git/GitHub, Postgres test pending setup.ps1
- 2026-11-06 | Setup (setup.ps1) | git=PASS git version 2.52.0.windows.1; python=PASS Python 3.11.9; uv_or_pip=PASS pip 26.1.2 from C:\Users\ANANNYA\AppData\Roaming\Python\Python311\site-packages\pip (python 3.11); node=PASS v24.11.1; docker=PASS Docker version 29.5.2, build 79eb04c; gh=PASS gh version 2.101.0 (2026-09-15); github=PASS https://github.com/KingKai31/hissa (PRIVATE); branch_protection=SKIP not allowed by GitHub plan (private repo on Free); postgres=FAIL compose up (port 5432 in use?) | Files: docs/STATE.md, setup_log.txt (local, git-ignored) | Open: Fix failed items, then re-run setup.ps1 (use -PostgresOnly if only Postgres failed)
- 2026-11-07 | Session 1 | Postgres setup fixed (compose: container_name hissa-db, port ${POSTGRES_PORT:-5433}); backend (uv, FastAPI, SQLAlchemy 2, Alembic 0001 incl. append-only trigger on events, Fernet PII fields, hash-chained events + outbox, pure state machine with guards, 4 API endpoints, idempotency via events.idempotency_key) | Files: backend/**, infra/docker-compose.yml, .env.example (FIELD_KEY=), docs/STATE.md | Tests: 57 passed, 0 failed | Open: .env needs FIELD_KEY set by owner before running server; guards for REACH->SAMVAD, HANDED_OVER->NOTICE_PERIOD, NOTICE_PERIOD->CERTIFIED (certificate_ref) are minimal placeholders; no endpoints yet for adding heirs/consents/documents (tests seed via ORM); idempotent-replay of a key only matches if request payload and to_state are identical; setup.ps1 not re-run
