# Deploy the front end to Netlify

Needs: the backend already deployed (docs/DEPLOY.md) and an operator key. `netlify.toml` sets base `frontend`, build `npm run build`, publish `dist` (that is `frontend/dist`), Node 22 and the SPA redirect.

1. Merge this change into the branch you will deploy. That branch must contain `netlify.toml`.
2. Netlify > Add new project > Import an existing project > GitHub > pick the repo.
3. Set "Branch to deploy" to that branch. Leave base directory, build command and publish directory as read from `netlify.toml`.
4. Add the environment variable `VITE_API_BASE_URL` = backend origin, e.g. `https://hissa-backend.onrender.com` (https, no trailing path). There is no default: the build fails without it.
5. Deploy. Copy the site origin, e.g. `https://your-site.netlify.app`.
6. Render > backend service > Environment > set `HISSA_CORS_ORIGIN` to that origin (scheme and host only, no trailing slash) and save; wait for the redeploy.
7. Wake the backend: open `<backend origin>/health` and wait for `{"ok":true}`.
8. Open the site, sign in with any username and the operator key. Then reload on `/welcome`: it must not 404.

Troubleshooting:
- "The server cannot be reached" at sign-in: `HISSA_CORS_ORIGIN` does not exactly match the site origin, or the backend is asleep or down.
- "Operator key rejected": wrong or revoked key, or a key from a different database.
- Changed `VITE_API_BASE_URL`: trigger a new deploy; the value is fixed at build time.
- Only one origin is allowed by the backend, so deploy previews cannot call it.
