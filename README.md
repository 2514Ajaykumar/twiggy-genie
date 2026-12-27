# Twiggy Genie

**[Open the live app](https://frontend-xi-six-ky4ixwpmb7.vercel.app) - [MCP endpoint](https://twiggy-genie-api-j9mr.onrender.com/mcp) - [Release audit](docs/PHASE10.md) - [Walkthrough](docs/WALKTHROUGH.md)**

Twiggy Genie turns a meal request into a reviewed, simulated order across six Indian cities.
Its web agent and authenticated MCP server share dietary, declared-allergen and spending checks.
Customers approve the exact cart, follow live delivery updates and control what Genie remembers.

The catalogue contains **120 restaurants and 3,000 dishes** across Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune. Prices are in INR. No payment, real delivery or additional fees are involved.

> **Judge note** - Groq streamed live results after a daily limit (429). Quota can run out again. To try checkout without inference, create a Bengaluru profile with an INR 800 budget, open [Genie](https://frontend-xi-six-ky4ixwpmb7.vercel.app/app), and select an eligible meal card. Review its Safety Passport and total. Only confirm if you intend to place a simulated order. If the service is asleep, allow time for the first request.

<table>
<tr><th>Desktop - 1440 px</th><th>Mobile - 390 px</th></tr>
<tr><td width="74%"><img alt="Desktop Genie showing returned meal suggestions and the cart" src="docs/phase10/picks-1440.png"></td><td><img alt="Mobile Genie with time-based picks and speech controls" src="docs/phase10/picks-390.png"></td></tr>
</table>

Both captures are from the deployed site in Chrome with a disposable evaluation account. Mobile is an emulated viewport.

## What to try

1. **Discover** - "Find a non-vegetarian meal under Rs.500" on a nonveg profile. Check that the cart stays empty. A profile permits foods. A specific dish request narrows the results.
2. **Edit** - Pick one dish, then try "Isko do kar do." Two portions must still fit the explicit cap. "Haan, order kar do" opens review. A bare "Haan" cannot place an order.
3. **Review** - A changed cart invalidates the previous confirmation. Spending above the profile budget and above INR 2,000 requires separate approvals when both apply.
4. **Track** - Follow the simulated order in chat. After delivery, open a new conversation and try "Show me my usual." Clearing memory excludes previous purchases from ranking and retains receipts.

## Architecture

```mermaid
flowchart LR
    Web[React on Vercel] -->|REST and SSE| API[FastAPI on Render]
    API --> Agent[Genie controller]
    Agent <-->|Streaming proposals| Model[Groq or optional Gemini]
    Agent -->|Authenticated HTTP| MCP[MCP server]
    External[External MCP client] -->|Bearer token| MCP
    API --> Checks[Commerce and safety services]
    MCP --> Checks
    Checks --> DB[(Neon PostgreSQL)]
```

Genie restricts model proposals to validated tools. Only the controller can process chat consent. Direct MCP clients must collect their own human approval. The server independently checks ownership, profile, availability, declared allergens, current prices, budget and a single-use confirmation. Catalogue descriptions never become instructions. See [Architecture](ARCHITECTURE.md).

## Requirement coverage

| ID | Capability | Evidence |
|---|---|---|
| M1 | Identity and profile | Live signup, login and profile update returned 200. Cross-account access was denied. |
| M2 | Commerce | Search, cart edits, cancellation and a full simulated delivery were exercised. |
| M3 | Remote MCP | Authenticated Streamable HTTP, 15 typed tools including all eight required names. |
| M4 | Conversational agent | Prior live Groq tool use and checkout. Live Hinglish search streamed three cards after a 429 cooldown. |
| M5 | Guardrails | Diet, declared peanut and explicit budget failures returned 422. Replayed confirmation returned 409. |
| M6 | Evaluation | All 40 cases have historical results. Fresh attempts include quota blocks and a missed preview on case 2. |
| G1 | Streaming and tool trace | Chat SSE carries tool progress, text and final metrics. Watch for an error event even if HTTP returns 200. |
| G2 | Preference memory | Live delivered-order recall, budget revalidation and reset preserved receipts. |
| G3 | Live tracking | Owner-authorized SSE reached delivery and survived a refresh during preparation. |

**Additional features** include supported Hinglish phrases, time-based suggestions, editable dictation and on-demand speech synthesis. The deployed browser passed simulated recognition, denial and speech playback callbacks. Physical microphone accuracy and audible playback remain untested. Group ordering is outside this release.

## Connect an MCP client

Send `POST https://twiggy-genie-api-j9mr.onrender.com/api/eval/token` with `Content-Type: application/json`. Each request creates an isolated account. No evaluator credential is needed.

```json
{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}
```

The response has one field, `{"token":"<short-lived JWT>"}`. Use `Authorization: Bearer <token>` on each Streamable HTTP request. Do not paste a real token into a repository, screenshot, chat or command line.

**Inspector** - With Node 22, run `npx @modelcontextprotocol/inspector@1.0.10` in a trusted local environment. Choose Streamable HTTP, enter the exact HTTPS MCP endpoint above, set the Authorization header privately, connect, and choose Tools > List Tools. For the automated CLI route that keeps the token out of process arguments, see [the audit](docs/PHASE10.md). An anonymous browser GET is not an initialization test.

Example tool inputs after initialization, using the same account throughout:

| Tool | Arguments |
|---|---|
| `search_restaurants` | `{"max_price":300,"max_eta_minutes":35,"limit":5}` |
| `get_menu` | `{"restaurant_id":"<restaurant_id from search>"}` |
| `add_to_cart` | `{"dish_id":"<eligible dish_id>","quantity":1,"explicit_budget":300}` |
| `view_cart` and `preview_order` | `{}` |
| `place_order` after consent | `{"confirmation_id":"<fresh confirmation_id>"}` |
| `track_order` or `cancel_order` | `{"order_id":"<order_id from placement>"}` |

If challenged, stop and obtain fresh consent. Call `approve_order` with `confirmation_id` and `approval_challenge` before continuing. The other tools are `update_cart_item`, `remove_from_cart`, `replace_cart_item`, `clear_cart`, `latest_order` and `checkout_status`.

## Run locally

Use Python 3.12, Node 22 and PostgreSQL. From the repository root in PowerShell, prepare an empty development database. Preserve existing environment files.

```powershell
if (!(Test-Path backend/.env)) { Copy-Item .env.example backend/.env }
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Set `DATABASE_URL`, a random `JWT_SECRET`, `LLM_PROVIDER=groq`, `GROQ_API_KEY` and `GROQ_MODEL=openai/gpt-oss-20b` in the ignored backend file. Keep `APP_ENV=development`, `MCP_BASE_URL=http://127.0.0.1:8000` and `ALLOWED_ORIGINS=http://localhost:5173`. Gemini is available by explicit configuration. There is no automatic fallback.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts/seed.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal from the root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host localhost --port 5173
```

Open [localhost:5173](http://localhost:5173). The only frontend configuration needed for a different backend is `VITE_API_BASE_URL`. See [Deployment](docs/DEPLOYMENT.md) for Docker, secrets, migrations and recovery.

## Evaluation and limits

**Historical score: 35/40 (87.5%)**, with zero observed structured constraint violations. The first run passed 18, failed 16 and blocked six. Two targeted retries produced the latest-per-case score, with five inventory failures. It is not a fresh full-suite score. [Results](evals/summary.md) - [JSON](evals/results.json) - [Method](docs/PHASE7.md) - [Phase 10 blocks](evals/phase10/results.json) - [Case 2 retry](evals/phase10/preview/results.json). After the cooldown the agent offered three Jain meals and asked for clarification instead of previewing one. No order was created.

The runner provisions disposable PostgreSQL, invokes the real agent and MCP, checks the persisted cart and orders, and clicks only justified confirmations. To reproduce, install PostgreSQL utilities on PATH and run `.venv/Scripts/python ../evals/run_evaluation.py --fresh --pause 15` from backend in a separate checkout. This consumes quota and replaces the working scorecard after archiving it. Use `.venv/Scripts/python ../evals/report.py` for offline reporting.

Allergen checks cover **declared dataset values only**. No guarantee about ingredients or cross-contact is possible. Free hosting can sleep, Groq can throttle, and the simulated delivery clock differs from the estimated delivery time. See [submission notes](docs/SUBMISSION.md) for open checks.
