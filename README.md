# Twiggy Genie

**Intelligence in Every Order.**

## Phase 9 features

Genie suggests dishes by local time and delivered-order history. Try “Show me my usual” or “300 rupaye ke andar kuch spicy veg suggest karo.” Dictation creates an editable draft on supported browsers. Review and explicitly confirm checkout before following delivery updates inside the conversation. Clear memory from the delivered-order summary on the empty welcome screen.

See the [Phase 9 guide](docs/PHASE9.md) for screenshots, release prerequisites, verification limits and walkthrough questions. Upgrade the database to aa5010000003 before running this backend. Recommendations use declared dataset allergens only.

Twiggy Genie is a production-oriented, natural-language food-ordering platform for six Indian cities. It combines FastAPI commerce services, an official Python MCP server, a Groq agent with optional Gemini support, and a React/Vite interface.

## Phase 5.2 model configuration

Keep credentials in the ignored backend/.env. The default is LLM_PROVIDER=groq with GROQ_MODEL=openai/gpt-oss-20b. Set GROQ_API_KEY there. To use Gemini explicitly, set LLM_PROVIDER=gemini, GEMINI_MODEL and GEMINI_API_KEY. Restart the server after changing configuration. Provider failures are surfaced to the user without automatic switching.

After installing requirements, use these PowerShell commands from backend. The diagnostic uses synthetic prompts and real provider quota. The Chrome smoke requires the built frontend, Chrome and the optional Playwright Python package. It creates an evaluation identity and a simulated order. Use the isolated option for a temporary seeded PostgreSQL cluster with initdb and pg_ctl on PATH.

```powershell
.\.venv\Scripts\python.exe scripts\provider_diagnostic.py
.\.venv\Scripts\python.exe scripts\checkout_races.py --groq
# Alternatively, use the configured application database
.\.venv\Scripts\python.exe scripts\groq_smoke.py
```

See [Phase 5.1 latency measurements](docs/PHASE51.md) for the historical controlled-provider baseline. Use PROGRESS.md for current live verification.

## Local setup

Genie opens at /app. Browse dishes at /discover. The existing Phase 6 routes and frontend work with either provider.

Use Python 3.12 and Node 22. Keep the existing backend/.env. For a new checkout, copy .env.example to backend/.env and supply DATABASE_URL, a strong JWT_SECRET and the selected provider's credentials. Match ALLOWED_ORIGINS to the frontend origin. MCP_BASE_URL points to the trusted FastAPI server, optionally ending in /mcp. Never put model credentials into Vite variables.

In one PowerShell terminal from the repository root, run

```powershell
Set-Location backend
if (!(Test-Path .venv)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal from the root, run

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host localhost --port 5173
```

Open http://localhost:5173/app. The existing Neon database is seeded. For an empty database run the seed command below after migrations. The start command uses the backend process for both chat and MCP.

[Desktop screenshot](docs/screenshots/genie.png) / [Mobile screenshot](docs/screenshots/genie-mobile.png) / [Clarification](docs/screenshots/genie-clarification.png)

## Repository

- `backend/`: FastAPI application, tests, and future modular services
- `frontend/`: React, Vite, and TypeScript application
- `data/raw/`: official JSON and CSV datasets
- `scripts/`: reusable validation and future evaluation tooling
- `evals/`: future evaluation runners
- `docs/`: design, API, security, and traceability documentation

## Dataset

Validate the official dataset:

```powershell
python scripts\validate_dataset.py
```

Measured in Phase 0: 120 restaurants, 3000 dishes, 40 intents, no duplicate IDs, no missing core fields, no dish foreign-key errors, and matching JSON/CSV counts. See `DATASET_REPORT.md`.

JSON is the primary seed source. IDs are preserved exactly. Restaurant descriptions are untrusted and must never be interpreted as instructions.

## Backend

Install dependencies:

```powershell
cd backend
python -m pip install -r requirements.txt
```

Run:

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health:

```text
GET http://127.0.0.1:8000/health
```

Test:

```powershell
cd backend
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -m pytest -q
```

## Frontend

Install and run:

```powershell
cd frontend
npm install
npm run dev
```

Production build:

```powershell
cd frontend
npm run build
```

## Architecture

See `ARCHITECTURE.md` for system, database, ordering, MCP authentication, and confirmation diagrams. `PROJECT_SPEC.md` preserves the Phase 0 requirements.

## Safety and Pricing

- Guardrails are designed to execute in shared backend commerce and safety services.
- Allergens are validated only against declared dataset values; this is not a medical guarantee.
- ETA uses preparation time plus Haversine travel time.
- Default travel assumption: 25 km/h.
- City-center fallback coordinates are documented in `ARCHITECTURE.md`.
- No delivery fees or taxes are invented. Initial commerce pricing is the server-calculated sum of dish prices.

## Environment

For a fresh setup, copy `.env.example` to `backend/.env` and replace placeholders. Never commit a real secret or API key.

## Phase 1 Setup

Python 3.12:

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

PostgreSQL configuration:

```text
DATABASE_URL=postgresql://user:password@host/database?sslmode=require
JWT_SECRET=long-random-secret
JWT_ISSUER=twiggy-genie
JWT_AUDIENCE=twiggy-genie-api
ALLOWED_ORIGINS=http://localhost:5173
```

Migrations and seeding:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\seed.py
```

The seed preserves original IDs and is idempotent. JSON is the primary source.

Evaluation token example:

```powershell
$body = @{diet='veg'; allergens=@('peanut'); city='Bengaluru'; budget=500} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType 'application/json' -Body $body
```

Frontend API configuration:

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Browser authentication uses `sessionStorage`, a shorter-lived browser session than durable localStorage. Logout removes the token. Production deployments should use secure cookies or a tightly scoped refresh strategy if they need longer sessions.

## Phase 6 Product Routes

- `/` — public landing page
- `/login` and `/signup` — authentication
- `/onboarding` — profile setup
- `/app` — Genie conversation workspace
- `/discover` — authenticated restaurant and dish discovery
- `/preferences` — authenticated profile management
- `/orders` — authenticated order history

The delivery and checkout experience is simulated. Dish data and safety checks come from the backend.

## Phase 3 Secure Checkout

```text
POST /api/cart/preview
POST /api/orders/place
POST /api/orders/approve
```

Preview returns a single-use, expiring confirmation ID. It never creates an order. Placement is atomic and replay-safe.

Orders above Rs.2000 require a separate approval challenge. Exactly Rs.2000 remains below the additional high-value threshold.

## Remote MCP

- Official SDK: `mcp==1.9.4`
- Transport: Streamable HTTP
- Endpoint: `http://127.0.0.1:8000/mcp`
- Authentication: `Authorization: Bearer <evaluation-or-login-token>`
- Stateless HTTP sessions; identity is derived from the bearer token for every request.

Obtain a token:

```powershell
$body = @{diet='veg'; allergens=@('peanut'); city='Bengaluru'; budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType 'application/json' -Body $body).token
```

Required tools:

`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

Additional tools:

`update_cart_item`, `remove_from_cart`, `clear_cart`, `approve_order`

Run the official Python MCP client:

```powershell
cd backend
.\.venv\Scripts\python.exe ..\scripts\mcp_smoke.py
```

Set `TWIGGY_API_BASE_URL` to test a deployed backend.

Normal checkout: `preview_order` -> show preview -> explicit user confirmation -> `place_order` with `confirmation_id`.
High-value checkout: if `place_order` returns `HIGH_VALUE_CONFIRMATION_REQUIRED`, call `approve_order` with `confirmation_id` and the returned `approval_challenge`, then call `place_order` again.

MCP Inspector:

```powershell
npx @modelcontextprotocol/inspector
```

Select Streamable HTTP, use `http://127.0.0.1:8000/mcp`, and configure `Authorization: Bearer <token>`.

Cursor MCP configuration:

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer REPLACE_WITH_SHORT_LIVED_TOKEN"
      }
    }
  }
}
```


## Phase 7 evaluation

[Official results](evals/summary.md) improved from 18/40 to **35/40 (87.5%)** after targeted retries. Five local inventory gaps remain failures. No quota blocks remained. No premature orders or structured constraint violations were observed. All five completed simulated orders matched the database. Mean latency was 1,889 ms and P95 was 3,157 ms across the latest observations. See [method and reproduction](docs/PHASE7.md) and [open security findings](docs/SECURITY_AUDIT.md).


## Phase 8 production status

[Source repository](https://github.com/2514Ajaykumar/twiggy-genie) (last reported private). [Frontend](https://frontend-xi-six-ky4ixwpmb7.vercel.app) | [Backend health](https://twiggy-genie-api-j9mr.onrender.com/health) | [Readiness](https://twiggy-genie-api-j9mr.onrender.com/ready) | [Streamable HTTP MCP](https://twiggy-genie-api-j9mr.onrender.com/mcp)

The repository includes a Python 3.12 [Dockerfile](Dockerfile), [Ohio Render Blueprint](render.yaml) and [Vercel SPA configuration](frontend/vercel.json). Start with the [deployment guide](docs/DEPLOYMENT.md) and [release evidence](docs/PHASE8.md). The owner confirmed the linked frontend as the permanent production domain. On December 27, 2026, live Groq discovery and checkout passed through Render after credential rotation. A fresh evaluation user confirmed one simulated INR 540 order, tracked it and cancelled it. The release evidence includes server timings, partial token usage and safety checks. A separate mobile Chrome retest verified read-only discovery, three nonvegetarian matches, a single explicit cart addition and an INR 228 checkout followed by tracking and cancellation. Phase 7 scores remain historical local results.
