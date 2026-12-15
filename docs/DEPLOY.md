# Deploy: Render free web service + Supabase Postgres

Host: Render. Free web service runs a Dockerfile as-is, the database is Supabase (Render's free Postgres expires in ~30 days, no backups), TLS and a public URL come free, no card needed (unconfirmed for your account). Fly.io and Railway need a card or give only trial credit.

## Env vars (set in the Render dashboard, none committed)

Set by render.yaml (non-secret, nothing to do): HISSA_ENV, HISSA_DEBUG, HISSA_LOG_LEVEL.

You must set, when Render prompts at Blueprint creation:
- [ ] DATABASE_URL: Supabase > Connect > Session pooler string (port 5432, host *.pooler.supabase.com). Paste as given (`postgresql://...`); the app rewrites it to `postgresql+psycopg://`. URL-encode special characters in the password. Do not use the transaction pooler (port 6543): psycopg 3 prepared statements break on it.
- [ ] FIELD_KEY (Fernet key, see step 1)
- [ ] HISSA_CORS_ORIGIN (front-end origin, scheme+host only, no path, no wildcard; required when HISSA_ENV is staging/production, startup fails otherwise)

Required, already wired: HISSA_ENV (must be production or staging), HISSA_DEBUG (must be false outside local), DATABASE_URL.
Optional, add in dashboard only if used: SARVAM_API_KEY, WHATSAPP_APP_SECRET, WHATSAPP_VERIFY_TOKEN, WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, RATE_LIMIT_PER_MIN, LYZR_WEBHOOK_URL, LYZR_WEBHOOK_SECRET.
Local compose only: POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, optional POSTGRES_PORT, BACKEND_PORT.

## Ten minutes

1. Generate the key locally (store it in your password manager; losing it makes stored encrypted data unreadable):
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
2. Push the branch to GitHub: `git push -u origin deploy-pack`, merge via PR.
3. Render dashboard > New > Blueprint > pick the repo > branch containing `render.yaml`.
4. Paste DATABASE_URL, FIELD_KEY and HISSA_CORS_ORIGIN when prompted > Apply. Build takes several minutes (opencv, ffmpeg).
5. Migration runs automatically on every start (`alembic upgrade head` in the image CMD). Failure to migrate stops the deploy.
6. Verify (replace host):
```powershell
curl https://hissa-backend.onrender.com/health
```
Expect `{"ok":true}` only. CORS check: `curl -i -H "Origin: https://your-frontend" https://<host>/health` returns `access-control-allow-origin` with exactly that origin; any other origin gets none.

## Local compose (backend + Postgres, digest-pinned images)

```powershell
copy .env.example .env   # fill values yourself; .env is git-ignored
docker compose -f infra/docker-compose.yml --env-file .env up -d --build db backend
```
Use HISSA_ENV=local locally. Backend: http://127.0.0.1:8001/health (BACKEND_PORT). Postgres is bound to 127.0.0.1 only.

## Before any demo or judging session

Hit `/health` a minute beforehand to wake the service (cold start 30-60 s), and confirm the Supabase project is not paused.

## Free-tier failures

- Cold start: web service sleeps after ~15 min idle; first request takes ~30-60 s (plus migration check). Health probes from outside will not keep it awake.
- Supabase free projects pause after about a week of inactivity (unconfirmed, check current terms); resume from its dashboard before a demo. Pooler connection limits are small; SQLAlchemy's default pool (5 + 10 overflow) is per instance. Free plan has no point-in-time backups: pg_dump yourself.
- Ephemeral disk: the container filesystem resets on each deploy and spin-down. Anything written to local disk (uploads, data/raw, generated packs) is lost. Only Postgres persists.
- 512 MB RAM: opencv/numpy/pandas/pdf stack may OOM under load. Only the backend service is deployed; outbox worker and MCP server are not (background workers have no free tier).
- Free instance has no autoscale; rate limiting is in-process, per instance.
- /docs and /openapi.json are deliberately served so reviewers can read the API.
