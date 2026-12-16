# Deploy to Render (backend + front end), database on Supabase

Blueprint: `infra/render.yaml`. The root `render.yaml` (backend only) and `netlify.toml` / `docs/DEPLOY_FRONTEND.md` are an alternative setup: do not apply them as well.

Ten minutes assumes the first Docker build (opencv, ffmpeg) is not slower than usual. Not yet run against a live Render account.

## Values to have ready

| Service | Variable | Value |
|---|---|---|
| hissa-backend | `DATABASE_URL` | Supabase > Connect > **Session pooler** string (port 5432, host `*.pooler.supabase.com`), as given (`postgresql://...`). URL-encode special characters in the password. Not the transaction pooler (6543). |
| hissa-backend | `FIELD_KEY` | Fernet key. **If this database already holds Hissa data, use the key that wrote it**, otherwise stored names cannot be decrypted. |
| hissa-backend | `HISSA_CORS_ORIGIN` | `https://hissa-frontend.onrender.com` (placeholder, corrected in step 5) |
| hissa-frontend | `VITE_API_BASE_URL` | `https://hissa-backend.onrender.com` (placeholder, corrected in step 5) |

Set by the Blueprint, nothing to paste: `HISSA_ENV=production`, `HISSA_DEBUG=false`, `HISSA_LOG_LEVEL=INFO`, `NODE_VERSION=22`.

The backend refuses to start without `DATABASE_URL`, `FIELD_KEY`, `HISSA_ENV`, `HISSA_DEBUG`, or (in production) `HISSA_CORS_ORIGIN`.

Optional, backend, only if the feature is used: `SARVAM_API_KEY`, `SARVAM_TTS_SPEAKER`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `RATE_LIMIT_PER_MIN` (default 120).

## Procedure

1. Only if the database is new, generate the key and save it in a password manager:
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
2. Merge the deployment PR (or pick its branch in the next step). Check the Supabase project is not paused.
3. Render > New > Blueprint > this repo > choose the branch > **Blueprint Path** `infra/render.yaml`.
4. Paste the four values above > Apply. One Blueprint creates both services; no manual ordering. The backend runs `alembic upgrade head` on every start.
5. Open each service and copy its real URL (Render adds a suffix if the name is taken). If either differs from the placeholder:
   - hissa-backend > Environment > `HISSA_CORS_ORIGIN` = front-end URL (scheme and host only) > Save and deploy.
   - hissa-frontend > Environment > `VITE_API_BASE_URL` = backend URL > Save, then **Manual Deploy** (the value is fixed at build time).
6. Check the backend; expect `{"ok":true}` and an `access-control-allow-origin` header equal to the front-end URL:
```powershell
curl.exe -i -H "Origin: https://hissa-frontend.onrender.com" https://hissa-backend.onrender.com/health
```
7. Create an operator key (only if you have none for this database). From `backend/` in a local checkout:
```powershell
$env:DATABASE_URL = "<session pooler string>"
```
```powershell
$env:FIELD_KEY = "<same key as Render>"
```
```powershell
python -m uv run python -m app.cli create-operator "demo"
```
8. Only if the demo cases are not there yet, seed them from the repo root. Run once: each run creates four new cases.
```powershell
$env:DEV_OPERATOR_KEY = "<operator key>"
```
```powershell
python -m uv run --project backend python scripts/demo_seed.py --url https://hissa-backend.onrender.com
```
9. Open the front end, sign in with any username and the operator key, open a case, reload on `/welcome` (must not 404).

## Before a live demonstration

The free backend sleeps after about 15 minutes idle and takes 30-60 s or more to wake. Two or three minutes before, run this until it prints `{"ok":true}`, then load the case list once. Repeat if you wait more than 10 minutes.
```powershell
curl.exe --retry 10 --retry-delay 6 --retry-all-errors --max-time 90 https://hissa-backend.onrender.com/health
```
`/health` does not touch the database, so loading the case list is the real check.

## Front end loads but every request fails

Open the browser's developer tools, Network tab, and repeat the action.

1. Request goes to the wrong host, or sign-in says the API is not configured: fix `VITE_API_BASE_URL`, then Manual Deploy the front end.
2. "Server cannot be reached", console shows a CORS error: `HISSA_CORS_ORIGIN` differs from the address bar origin (suffix, `http`, custom domain). Only one origin is allowed. Fix it, redeploy the backend, rerun step 6.
3. `/health` fails or times out: backend asleep, crashed or out of memory (512 MB). Read its logs. `missing required settings` / `invalid settings` names the variable. An Alembic or connection error means `DATABASE_URL` is wrong or Supabase is paused.
4. `/health` works but other calls return 500: database. Search the backend logs for the `correlation_id` in the response. A decrypt error means the wrong `FIELD_KEY`.
5. 401: the key belongs to another database or is revoked. 403: a lender key. 429: rate limit.

## Limits

- Container disk is wiped on every deploy and spin-down; only Postgres persists. Without files in `data/raw`, valuation figures are synthetic.
- Only the API is deployed, not the outbox worker or MCP server.
- Supabase exposes the `public` schema through its own REST API: check its Security Advisor for tables without row-level security (`api_keys` in particular) before loading anything that is not synthetic.

## Local compose

```powershell
copy .env.example .env
```
Fill `.env` (git-ignored), use `HISSA_ENV=local`, then:
```powershell
docker compose -f infra/docker-compose.yml --env-file .env up -d --build db backend
```
Backend: http://127.0.0.1:8001/health
