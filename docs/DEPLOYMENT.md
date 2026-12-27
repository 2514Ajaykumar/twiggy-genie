

# Twiggy Genie deployment

## Decision and access gate

Use an owner-controlled **private** GitHub repository. Never give a secret to chat or commit a local environment file. Public web services and repository visibility are independent. The repository, last reported private, is [2514Ajaykumar/twiggy-genie](https://github.com/2514Ajaykumar/twiggy-genie) on main. Its existing README commit is preserved. Check the event's creation window and visibility rules with the organizer before publication. Git dates cannot establish platform repository creation time.

Use [Render Ohio](https://render.com/docs/regions) for the existing Neon us-east-2 project and [Vercel Vite](https://vercel.com/docs/frameworks/frontend/vite) for the SPA. Do not authorize paid resources. [Render Free](https://render.com/docs/free) shares 750 hours per workspace/calendar month, sleeps after 15 idle minutes, has cold starts and bandwidth/build quotas, and may suspend for excessive external traffic. Never create a temporary Render database. [Vercel Hobby](https://vercel.com/docs/plans/hobby) is subject to personal/noncommercial eligibility and usage limits. Confirm eligibility before using it for this event. [Neon](https://neon.com/pricing) and [Groq](https://console.groq.com/docs/rate-limits) have independent project or organization limits. Check actual plans and billing caps in their dashboards. Existing account charges are unknown.

No availability guarantee through January 31, 2027. Keep projects, account links, keys and production domains active through that date. Monitor usage at least weekly and again before judging, including Neon storage, compute and transfer, Groq remaining quota, and workspace hours. Verify health, readiness and a real authorized search before judging. Allow for cold starts. Do not use artificial traffic to defeat idle rules. Obtain owner approval before any paid change.

## Existing deployment

[Frontend](https://frontend-xi-six-ky4ixwpmb7.vercel.app) | [Backend health](https://twiggy-genie-api-j9mr.onrender.com/health) | [Readiness](https://twiggy-genie-api-j9mr.onrender.com/ready) | [Streamable HTTP MCP](https://twiggy-genie-api-j9mr.onrender.com/mcp)

The owner confirmed the frontend link as the permanent Vercel production domain. Set ALLOWED_ORIGINS to https://frontend-xi-six-ky4ixwpmb7.vercel.app without a trailing slash. Both chat and evaluation preflights returned the exact origin. VITE_API_BASE_URL should be https://twiggy-genie-api-j9mr.onrender.com without a trailing slash. Keep the server MCP_BASE_URL on loopback. The Blueprint disables automatic service deploys. Select Manual Deploy > Deploy latest commit on the Render service and match the live commit with GitHub main. Verify the search_restaurants input schema includes nonveg_only before retesting the new behavior. Rotate exposed provider credentials at the provider and in Render and the ignored local environment file. Keep JWT_SECRET stable for approval-state decryption.

## Production verification on December 27, 2026

The earlier Groq 401 cleared after rotation. The [live checkout record](PHASE8.md) covers authenticated SSE, model usage, recovery and cancellation. Check SSE errors and usage even on HTTP 200. Keep JWT_SECRET stable. A separate mobile Chrome run also confirmed production model usage and checkout after rotation. When verifying a release, check that discovery emits recommendations without cart writes, one explicit add persists exactly one unit, and no order appears before confirmation. See the [browser retest](PHASE8.md#final-phase-8-browser-retest).

Health does not expose a commit. Compare Render Events with GitHub main when repository access is available. The new laptop received Repository not found from origin. Current visibility and deployed SHA remain unconfirmed.

For local checks on this laptop use backend/.venv/check/Scripts/python.exe. The copied parent environment points to the former laptop. Put PostgreSQL 19 bin on PATH for disposable clusters. For Inspector, prepend backend/.venv/node22/node_modules/node/bin to PATH for that process. Node 24.14.0 crashed during Inspector calls. Node 22.24.0 passed the same suite.

## Initial setup

1. Sign into Render and Vercel with the GitHub account that owns the repository. Grant each platform access only to the private Twiggy Genie repository. Use main and leave repository visibility private. Do not enter secrets into the SPA project.

2. In Vercel, import that repository under the eligible account. Set root directory `frontend`, framework Vite, Node 22, install command `npm ci`, build `npm run build`, output `dist`. Reserve the production domain. Do not use an ephemeral preview origin. If an initial build is needed to assign the domain, leave the backend URL unset and redeploy after step 4. No user authentication tests until both production origins are configured.
3. Verify the selected Neon project and branch in its dashboard. Check backups. Run the migration commands once from a trusted checkout with the correct backend environment. Do not run migrations on every cold start. Never reset the database. Existing verified data needs no seed. Only for an empty authorized catalogue, use `.venv/Scripts/python scripts/seed.py` from backend. Its upsert updates catalogue rows, so review any drift first.
4. In Render, select New Blueprint, connect the same private repository, choose main, review root `render.yaml` and confirm exactly one free Ohio Docker web service. Enter the three prompted values in Render only. Keep the generated JWT key stable. Check the account estimate before applying. Verify the actual HTTPS backend URL from the dashboard. Set Vercel Production `VITE_API_BASE_URL` to that origin without trailing slash, then redeploy Vercel. Check Render `ALLOWED_ORIGINS` exactly matches the final frontend HTTPS origin and redeploy if changed. Keep auto deploy off until verified. No custom backend domain without adjusting MCP host validation.
5. Only share the resulting public frontend and backend URLs for verification. Never share a bearer token or platform key. See PHASE8.md for observed checks.

## Render settings

| Variable | Value |
|---|---|
| DATABASE_URL | Existing Neon PostgreSQL connection URI with TLS required, Render secret |
| JWT_SECRET | Generated Render secret, at least 32 random bytes. Also derives per-user and per-conversation Fernet keys for pending approvals. Rotation invalidates sessions and old approval state. |
| GROQ_API_KEY | Groq secret, backend only |
| ALLOWED_ORIGINS | Exact HTTPS SPA origin, no path, trailing slash or wildcard |
| APP_ENV / PORT | production / 10000 |
| MCP_BASE_URL | http://127.0.0.1:10000 for authenticated internal HTTP. Public clients use the actual HTTPS backend plus /mcp. |
| RENDER_EXTERNAL_HOSTNAME | Supplied by Render for MCP Host validation |
| LLM_PROVIDER / GROQ_MODEL | groq / openai/gpt-oss-20b |
| LLM_TIMEOUT_SECONDS | 45 |
| AGENT_MAX_TOOL_CALLS / AGENT_MAX_MODEL_STEPS / AGENT_MAX_HISTORY_MESSAGES | 15 / 8 / 16 |
| JWT_ALGORITHM / JWT_ISSUER / JWT_AUDIENCE | HS256 / twiggy-genie / twiggy-genie-api |
| JWT_EXPIRY_MINUTES / CONFIRMATION_EXPIRY_SECONDS | 60 / 300 |

## Build and release commands

```powershell
docker build --pull -t twiggy-genie:phase8 .
# With production settings exported privately in the current shell, use a test DB for local runs.
docker run --rm -p 127.0.0.1:10000:10000 -e DATABASE_URL -e JWT_SECRET -e GROQ_API_KEY -e ALLOWED_ORIGINS twiggy-genie:phase8
```

From a separate terminal in the root, use the appropriate authorized database environment.

```powershell
Set-Location backend
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pip check
.venv/Scripts/python -m alembic current
.venv/Scripts/python -m alembic heads
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m alembic current
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
.venv/Scripts/python -m pytest -q --tb=short
npm.cmd install --prefix .venv/inspector --ignore-scripts @modelcontextprotocol/inspector@1.0.10 --no-fund
.venv/Scripts/python ../evals/security_checks.py
.venv/Scripts/python scripts/checkout_races.py
.venv/Scripts/python scripts/checkout_races.py --smoke
Set-Location ../frontend
npm.cmd ci
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run build
npm.cmd audit
```

## Release checks

Use the assigned URLs only. Check TLS, GET /health and /ready after idle and again warm. Use isolated evaluation accounts. POST /api/eval/token with `{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}`. Keep the returned token in memory only. Check anonymous denial, authenticated initialization and schemas on /mcp via the SDK and Inspector. Exercise search, menu, cart, preview, authorized simulated order, tracking, cancellation, replay and owner isolation. Verify the browser signup, onboarding, login, deep links, streaming, tool timeline, multi-turn edits, Safety Passport, cart, approval stages, tracking, mobile layout and error recovery. Measure first meaningful SSE event separately from total latency. Redact account and session information in screenshots. Use only declared dataset allergens. Roll back to the previous compatible application image and frontend build if verification fails. Never downgrade or reset production data automatically.

