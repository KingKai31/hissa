# Hissa
Back office that takes stuck dead-owner land cases (Varas Nond MH / Pauti Nondani KA) to a clean filing, and gives lenders a conservative "lendable today?" card.
Folders: backend/ (FastAPI, case state machine) · rules/ (succession rules engine, MH/KA packs) · mcp_server/ · lyzr_flows/ · voice/ · valuation/ · eval/ · data/ (raw = git-ignored, synthetic) · infra/ · docs/ · frontend/ (not started)
Start Postgres: copy .env.example to .env, fill POSTGRES_* locally, then:
  docker compose --env-file .env -f infra/docker-compose.yml up -d
Stop (keeps data): docker compose --env-file .env -f infra/docker-compose.yml down
Session rules: CLAUDE.md · plan: docs/PLAN.md · status: docs/STATE.md
