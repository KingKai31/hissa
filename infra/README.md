# infra - docker compose project `hissa`
- `db` Postgres 16 (host port `POSTGRES_PORT`, default 5433); `backend` (migrates, then serves; `BACKEND_PORT`, default 8001); `outbox` (webhook dispatcher, idle without `LYZR_WEBHOOK_URL`); `mcp` (`MCP_PORT`, default 8000; needs `MCP_AUTH_TOKEN`).
- Start: `docker compose -f infra/docker-compose.yml --env-file .env up -d --build` (all secrets come from `.env`; none are in the file). `up -d db` alone still works.
- Image: `infra/Dockerfile.backend` (build context = repo root; includes ffmpeg for WhatsApp voice notes).
