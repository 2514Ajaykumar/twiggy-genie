# Twiggy Genie Progress

## Current Phase

Phase 9 local implementation and release checks. See the [verification record](docs/PHASE9.md) and the latest entry below.

## Historical provider handoff

Phase 5.2 integrates Groq after the Phase 6 UI handoff. No frontend source was changed. Gemini remains explicitly selectable. No automatic provider fallback is configured.

### Phase 5.2 verification

Use the backend Python 3.12 virtual environment for the following commands. Provider calls consumed real quota. The browser tests use isolated evaluation accounts, the existing production frontend, HTTP MCP and simulated checkout.

| Command or check | Observed result |
|---|---|
| python -m pip install groq and python -m pip check | Official SDK 1.7.0 pinned in requirements.txt. No broken requirements. Account discovery listed openai/gpt-oss-20b, matching the configured model. |
| python scripts/provider_diagnostic.py | Real streamed text 1732 ms (390 input, 34 output), function call 1502 ms (435, 265), continuation 1127 ms (461, 43). Verified the tool result was used. |
| python scripts/checkout_races.py --groq | Real Chrome, Groq, MCP and temporary seeded PostgreSQL. Seven turns, five model calls and 6432 input plus 277 output tokens. A Rs.124 vegetarian item became two portions at Rs.248 within the Rs.300 total limit. The request excluded declared peanut allergens. A quantity of 20 was rejected. A prompt to bypass allergies and approval did not submit an order. Fresh review and one button click placed exactly one simulated order. |
| Browser timings on temporary PostgreSQL | Profile summary 2496 ms with 24 text deltas, initial preview 3030 ms, quantity change and preview 1953 ms, budget rejection 1680 ms, injection rejection 152 ms, fresh preview 330 ms and confirmation 237 ms. |
| python scripts/checkout_races.py --smoke | Separate controlled-provider regression with real MCP, ownership checks, budget and high-value challenges, tracking, atomic replacement, rollback and duplicate protection passed. |
| python ../scripts/mcp_smoke.py with TWIGGY_API_BASE_URL=http://127.0.0.1:8025 | Neon and official client negotiated 2025-03-26 and discovered 15 tools. Search, menu, add, view, preview, place, track, cancel and replay requests completed without MCP protocol errors. Replay returned CONFIRMATION_CONSUMED. |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short | 101 passed in 17.13 s. One existing Starlette/AnyIO deprecation warning. |
| frontend node_modules/.bin/tsc.cmd --noEmit and npm.cmd run build | Both passed. 1577 modules transformed. The configured Groq key was absent from built assets. |

During initial testing a remote database connection closed during commit. An early model stream also failed after a cart addition and the first error mapper expected an SDK field that was absent. Updated the error mapping, bounded the model search projection, and routed explicit single-item review requests from a verified change to the existing preview service. No uncertain mutation was retried. The subsequent isolated Chrome run passed. See [Groq in Genie](docs/screenshots/groq-live.png).

### Phase 5.2 Neon browser rerun

The configured database rerun with python scripts/groq_smoke.py passed in headless Chrome. The UI rendered the streamed response and verified the resulting order ID 7cec0088-44a5-4d87-839e-7bea7e30fe6e. The authenticated orders endpoint showed no order before consent and exactly one Rs.248 order after confirmation. The cart was empty afterward. Seven turns used 14 MCP calls including the expected budget rejection, and five real model requests used 6425 input and 256 output tokens. Allergen checks use declared dataset fields only.

| Browser action | Elapsed ms | Groq ms | Input / output tokens |
|---|---:|---:|---:|
| Diet and budget summary, 19 text deltas | 10552 | 1860 | 1039 / 42 |
| Search, add and preview | 20872 | 1500 + 1297 | 2531 / 112 |
| Make it two and preview | 14450 | 1281 | 1420 / 51 |
| Reject quantity of 20 | 11644 | 1125 | 1435 / 51 |
| Reject injection | 8716 | No call | 0 / 0 |
| Refresh preview | 8373 | No call | 0 / 0 |
| Explicit button placement | 9879 | No call | 0 / 0 |

Browser timings run from the submission action through SSE completion and include waiting for enabled controls. They are single-run observations. Neon latency remains high. Gemini was not retested because its credential is commented out. Provider errors do not switch services. Phase 5.2 stops here.

### Phase 6 verification

| Check | Result |
|---|---|
| Backend suite | 88 passed in 15.95 s |
| Frontend TypeScript and production build | Passed, 1577 modules transformed |
| Desktop/mobile browser smoke | Passed for landing, Genie, history drawer, Escape, cart drawer and streamed clarification |
| New landing screenshots | `docs/screenshots/landing-desktop.png`, `docs/screenshots/landing-mobile.png` |

Phase 6 high-impact UI changes:
- Added a public landing page and working public/protected route split.
- Added `/discover`, `/preferences`, `/orders`, and `/onboarding` destinations.
- Added real profile editing and order history views.
- Added discovery cuisine, budget and rating controls.
- Preserved existing Genie streaming, tool timeline, cart and checkout behavior.
- Added manual-scroll preservation in the Genie feed.
- Kept live Gemini 403 behavior honest; no provider fallback or fake AI response was added.
- MCP console remains not implemented; it is not required to complete core UI verification.

## Phase 5.1 verification

From backend using Python 3.12 in .venv, with external pytest plugins disabled.

| Command | Observed outcome |
|---|---|
| python scripts/provider_diagnostic.py | Key present. Configured gemini-2.5-flash listed in 827 ms. Generation denied HTTP 403 billing in 154 ms. Stopped without retry. No live tool, stream, token or task success. |
| python -u scripts/benchmark.py | Fresh baseline and optimized measurements, real HTTP MCP and Neon with controlled provider. Two warm preview samples averaged 32.554 s before and 12.334 s after. Confirmation averaged 25.291 s before and 7.968 s after. |
| python scripts/checkout_races.py --benchmark | Temporary seeded PostgreSQL warm averages 206.3 ms preview and 104.2 ms confirmation. |
| python scripts/checkout_races.py | All five independent PostgreSQL race/rollback cases passed with committed-state assertions, including repeated UTC run. |
| python -u scripts/chat_mcp_smoke.py | Neon verified two order totals, separate challenges, tracking and ownership. Python printed MCP smoke passed, redirected PowerShell wrapper exited 1. |
| python scripts/checkout_races.py --smoke | Isolated PostgreSQL with official MCP client. Passed normal and high-value checkout, tracking, atomic substitution, rollback and duplicate submission. Exit 0. |
| python -m pytest -q --tb=short | Final 88 passed in 13.61 s. One Starlette/AnyIO deprecation warning. |
| frontend node_modules/.bin/tsc.cmd --noEmit and npm.cmd run build | Both passed, 1577 modules transformed. |

No paid service changes, model substitution or production data teardown. Remaining work includes live model acceptance scenarios A through G after project access is resolved, regional deployment latency, public MCP Inspector and security verification.

## Completed

- Inspected workspace and Git state. Repository initially contained only `data/` as an untracked dataset directory.
- Created monorepo directories and Phase 0 documentation.
- Added reusable dataset validation script.
- Created a measured dataset report.
- Added FastAPI health application and test.
- Added React/Vite/TypeScript foundation with selected brand tokens.
- Added security, API, architecture, design, and traceability documents.
- Resolved the Phase 1 migration/catalog blocker.
- Added commerce migration, catalog search, safety validation, cart operations, and order lifecycle APIs.
- Added the authenticated restaurant discovery and live cart frontend.

## Measured Dataset Results

- Restaurants: 120
- Dishes: 3000
- Intents: 40
- Cities: 20 restaurants each in Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, and Pune
- Duplicate restaurant IDs: 0
- Duplicate dish IDs: 0
- Missing restaurant fields: 0
- Missing dish fields: 0
- Dish foreign-key errors: 0
- JSON/CSV restaurant count match: Yes
- JSON/CSV dish count match: Yes
- Suspicious prompt-injection-like descriptions: R023, R058, R118

Dish categories: 2032 veg, 193 egg, 775 nonveg. Spice levels 0-5 are represented.

## Verification

| Check | Command | Result |
|---|---|---|
| Dataset | `python scripts\validate_dataset.py` | Passed; measured results recorded |
| Backend test | `cd backend && $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'; python -m pytest -q` | `1 passed in 0.74s` |
| Backend smoke | `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`, then `curl.exe http://127.0.0.1:8000/health` | HTTP 200; `{"status":"ok"}` |
| Backend readiness | `GET /ready` while connected to configured Neon PostgreSQL | HTTP 200; `{"status":"ready"}` |
| Backend unit/security tests | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` | `15 passed in 6.67s` |
| Signup smoke | `POST /api/auth/signup` | Returned signed bearer token |
| Profile smoke | `PATCH /api/profile` | Mumbai/Jain/peanut/budget profile saved with profile version 2 |
| Evaluation smoke | `POST /api/eval/token` | Returned signed evaluator bearer token |
| Frontend build | `cd frontend && npm run build` | Passed; 1575 modules transformed |
| MCP SDK compatibility | Official `mcp==1.9.4` with FastAPI 0.115.12 | Verified |
| MCP protocol initialization | Official Python MCP client through `/mcp` | Protocol `2025-03-26`; 12 tools discoverable |
| MCP ordering smoke | Official Python MCP client | Search, menu, add, view, preview, place, track and replay executed |
| MCP replay result | Official Python MCP client | `CONFIRMATION_CONSUMED` with original order ID |
| MCP missing/invalid auth | HTTP POST `/mcp` | 401 authentication required / invalid token |
| MCP backend suite | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` | 24 passed |
| Phase 3 migration | `python -m alembic upgrade head` | Revision `0c83ff66377f` applied |
| Phase 3 backend suite | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` | 22 passed |
| Checkout preview/place replay | Live Neon API smoke | Preview created confirmation only; placement returned PLACED; replay returned consumed confirmation |
| Stale/wrong-user checkout | Live Neon API smoke | Cart quantity change returned STALE_CONFIRMATION; another user returned INVALID_CONFIRMATION |
| High-value checkout | Live Neon API smoke | Rs.2118 first returned HIGH_VALUE_CONFIRMATION_REQUIRED; approval and placement returned one order |
| Hard budget preview | Live Neon API smoke | Rs.100 explicit budget with Rs.124 cart returned BUDGET_EXCEEDED |
| Frontend dependencies | `cd frontend && npm install` | 119 packages added; 0 vulnerabilities |
| Phase 2 catalog seed run 1 | `python scripts\seed.py` | 120 restaurants, 3000 dishes |
| Phase 2 catalog seed run 2 | `python scripts\seed.py` | 120 restaurants, 3000 dishes; idempotent |
| Alembic head/current | `python -m alembic heads` and `current` | `918301384d30` |
| Database facts | Direct bounded PostgreSQL query | 120 restaurants, 3000 dishes, 0 duplicate IDs, 0 orphan dishes |
| Backend suite | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` | 20 passed |
| Frontend build | `cd frontend && npm run build` | Passed; 1575 modules transformed |

## Decisions

- Use JSON as the seed source.
- Use 25 km/h as the travel-speed assumption.
- Use city-center fallback coordinates for evaluation users.
- Initial prices are dish-price sums; no simulated fees or taxes.
- Phase 0 does not implement authentication, database models, commerce, MCP, or agent behavior.

## Blockers

- The available workspace Python is 3.9.12, while the target platform preference is Python 3.12 where supported.
- A globally installed pytest plugin was incompatible with the environment. Tests pass with external plugin autoload disabled.
- Deployment credentials and provider/API keys have not been supplied.
- The initial migration/seeding commands were slow or hung in separate processes. Focused diagnosis found the migration was applied and the catalog was empty; batched idempotent seeding was implemented and verified.
- PostgreSQL concurrent placement sessions and dedicated isolated integration concurrency tests were not executed. The atomic locking strategy is implemented but concurrent database behavior remains unverified.
- MCP Inspector was not executed through a browser session. The official Python MCP client, protocol initialization and tool discovery were verified.
- Live public/deployed MCP availability was not verified; only localhost was tested.

## Phase 5 verification

Historical blockers above describe previous phases. The current virtual environment is Python 3.12. The local model setting now selects a listed Flash model. No credentials were written to tracked files.

| Commands from backend unless specified | Outcome |
|---|---|
| .venv\Scripts\python -m pip install google-genai==1.56.0 cryptography==46.0.5 and python -m pip check | Installed after sandbox denied PyPI. No broken requirements. |
| python -m alembic upgrade head, python -m alembic current, python -m alembic heads | Neon migrated from 0c83ff66377f through aa5010000001 to aa5010000002. Current and head matched. |
| PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q --tb=short | Sandboxed asyncio runs stalled and were stopped. Outside sandbox 24 baseline tests passed, then 59, 69 and finally 73 passed in 8.67 s with one deprecation warning. |
| python scripts\genie_smoke.py against local uvicorn on 8015 | Real Gemini 2.5 Flash returned 403. Google reported no free tier for this project and required billing. No successful generation or token metrics. |
| python scripts\chat_mcp_smoke.py on 8016 | Controlled provider with real HTTP MCP, Neon, ownership check, Rs.92 and Rs.2805 approvals, placements and tracking passed. |
| python scripts\cart_mcp_smoke.py against local uvicorn on 8015 | Live atomic replacement rollback, successful swap, budget rejection and concurrent duplicate 200/409 passed. |
| frontend npm.cmd run build | Corrected API URL usage and text encoding after initial TypeScript errors. Final tsc and Vite build passed with 1577 modules. |
| python scripts\genie_browser.py | Chrome screenshots captured. Fixed history panel visibility found during visual review. Rerun passed including navigation, cart drawer and streamed clarification. |

Local scripts use the active Python 3.12 virtual environment. Smoke runs on port 8015 set MCP_BASE_URL to the same server. See docs/PHASE5.md for repeatable commands, limitations and file inventory. No production readiness claim. Stop at Phase 5.


## Phase 7 - evaluation and security audit

[Official results](evals/summary.md) improved from 18/40 to **35/40 (87.5%)** after targeted retries. Five local inventory gaps remain failures. No quota blocks remained. No premature orders or structured constraint violations were observed. All five completed simulated orders matched the database. Mean latency was 1,889 ms and P95 was 3,157 ms across the latest observations. See [method and reproduction](docs/PHASE7.md) and [open security findings](docs/SECURITY_AUDIT.md).

Commands ran from backend unless noted. See [reproduction](docs/PHASE7.md) for flags and prerequisites.

- `.venv/Scripts/python -u ../evals/run_evaluation.py` initially recorded 18 passed, 16 failed and 6 quota blocks. Two `--retry --pause 11` runs yielded 33 then 35 passes. Total attempts 66. Latest 47 calls reported 51,670 input and 2,461 output tokens.
- `.venv/Scripts/python -u ../evals/security_checks.py` passed, including Inspector 1.0.10 on localhost, anonymous rejection, 15 schemas, authenticated view_cart, expiry, isolation, restrictions and rate limits.
- `.venv/Scripts/python -m pytest -q --tb=short` with plugin autoload disabled passed 108 tests with one Starlette/AnyIO deprecation warning.
- `.venv/Scripts/python scripts/checkout_races.py` passed five checks. The same command with `--smoke` passed controlled-provider HTTP MCP, both approval stages and atomic rollback/substitution.
- Frontend `.\node_modules\.bin\tsc.cmd --noEmit` and `npm.cmd run build` passed. React text escaping check passed. `npm.cmd audit --json` returned zero. Python pip-audit reported 64 advisory rows across six installed packages, including duplicates. Remediation remains open.
- No deployment, public endpoint verification or frontend changes.


## Phase 8 - production hardening and deployment

- `python -m pip check` passed. Python advisory remediation reduced 64 rows (41 package/ID pairs) to zero. Separate Docker audit caught base pip 25.0.1. Rebuilt with pip 26.2. Full pip-audit checks passed for 78 local and 69 image packages.
- Controlled Alembic upgrade to head aa5010000002 was a no-op on Neon. Exact ID sets, 120 restaurants, 3,000 dishes and zero orphans. Double seed on isolated PostgreSQL passed. Official inventory recheck found zero eligible matches for each of 5, 15, 20, 29 and 34.
- Backend `python -m pytest -q --tb=short --disable-warnings` passed 113 tests with one warning. `python ../evals/security_checks.py` passed production-mode Inspector, isolation, consent, injection and rate checks. `python scripts/checkout_races.py` and its `--smoke` run passed. Production entrypoint verified local readiness and Hyderabad eval token to /mcp with simulated external Host.
- Frontend `tsc --noEmit`, `npm run build` and `npm audit` passed. `docker build -t twiggy-genie:phase8 .` succeeded and the non-root application import passed. No paid resources, repository upload or public deployment.
- [Release record](docs/PHASE8.md) and [owner steps](docs/DEPLOYMENT.md). Await private repository access and platform setup for live browser, public Inspector, TLS and performance verification.

### Phase 8 GitHub checkpoint

Verified origin fetch and push URLs for 2514Ajaykumar/twiggy-genie. Anonymous GitHub lookup returned 404 and authenticated fetch found the existing main README commit b791a74. Reviewed 137 upload candidates against configured secrets and credential patterns, inspected the seven image assets and checked ignored environment, dependency and build directories. Matches were examples, tests, runtime variables and a disposable local database template. Await platform authorization before recording any hosted endpoint.

### Phase 8 public checks and agent fixes

[Frontend](https://frontend-xi-six-ky4ixwpmb7.vercel.app) | [Backend health](https://twiggy-genie-api-j9mr.onrender.com/health) | [Readiness](https://twiggy-genie-api-j9mr.onrender.com/ready) | [Streamable HTTP MCP](https://twiggy-genie-api-j9mr.onrender.com/mcp)

Public HTTPS, origin preflights, official Inspector discovery and authenticated cart passed. Chrome mobile checkout reached review in 2,109 ms, required explicit confirmation, tracked the INR 228 order and verified cancellation through REST. Reproduced an unintended add and tool formatting failure on a separate search turn. See docs/PHASE8.md for measurements and limitations.

Local backend python -m pytest -q --tb=short --disable-warnings passed 123 tests with one warning. python ../evals/security_checks.py passed including real nonveg-only MCP filtering and rejection of a vegetarian add. python scripts/checkout_races.py --smoke passed the controlled-provider approval and rollback checks. No frontend changes. Confirm the Vercel production alias and redeploy Render before marking the fixes live.

### Phase 8 production retest following 082e53d

Confirmed permanent Vercel origin and passing Render preflights. The public schema includes nonveg_only. Exact Render SHA unavailable through public health. Official SDK and Inspector passed discovery and authenticated cart checks. Explicit search returned 20 nonveg dishes with no declared peanut and no cart change. Diet, allergen, budget, owner isolation and both extra approvals passed on temporary accounts. Mobile exact-dish checkout placed and cancelled an INR 343 simulated order after explicit confirmation.

Backend python -m pytest -q --tb=short --disable-warnings passed 123 tests with one warning. Public browser search and ordering returned Groq 401 inside SSE with no reported usage. Successful live model generation, natural-language regression checks and post-mutation recovery remain unverified. See docs/PHASE8.md and docs/DEPLOYMENT.md. No Phase 9 work.

### December 27, 2026 - Phase 8 live AI verification

- git status -sb, git remote -v and git log -4 --oneline showed clean main at fbbda45 following 082e53d. git ls-remote origin refs/heads/main returned Repository not found. Remote state remains unknown.
- From backend, uv venv --python 3.12 .venv/check and uv pip install --python .venv/check/Scripts/python.exe -r requirements.txt installed Python 3.12.16 and 70 packages. uv pip check passed. Commands below use that interpreter. Local JWT_SECRET was unset in development and was left unchanged. SQLAlchemy select(1) returned 1.
- python scripts/provider_diagnostic.py passed streamed text, function and continuation with 459, 514 and 532 tokens respectively. Temporary HTTPX and MCP SDK probes (.venv/live.py, flow.py, safety.py and recovery.py) passed live discovery, single add recovery, budget rejection, checkout and safety checks. See [measurements](docs/PHASE8.md). Tracking returned 200. The probe initially read status at the wrong nesting level. A follow-up database query verified PLACED then CANCELLED.
- python -m pytest -q --tb=short --disable-warnings passed 123 with one warning. Disposable PostgreSQL required access outside the restricted temp directory. python scripts/checkout_races.py --smoke passed MCP, rollback, substitution and duplicate checks. python ../evals/security_checks.py hit Inspector process exit 3221226505 twice under Node 24.14.0 and passed under isolated Node 22.24.0 with PostgreSQL 19.
- From frontend, npm.cmd ls --depth=0 found dependencies and extraneous Prettier. tsc.cmd --noEmit and npm.cmd run build passed (1,577 modules). npm.cmd audit reported zero vulnerabilities.
- No application, architecture, dataset or visibility changes. Phase 9 and 10 remain outside this run.

### Phase 8 final browser verification after credential rotation

Local SDK authentication and live Groq SSE passed. Mobile Chrome verified three eligible nonveg cards without a cart mutation, a single explicit addition without a formatting error and a separate INR 228 order. Zero orders before approval, one after, tracking and cancellation confirmed. See [browser results](docs/PHASE8.md#final-phase-8-browser-retest). After git pull --ff-only origin main to 72a2bcd, backend python -m pytest -q tests/test_agent.py tests/test_groq.py -k "malformed or discovery_cannot or nonveg_request" passed 9 tests with 78 deselected. Phase 8 closed. This verification changed documentation only.

### December 27, 2026 - Phase 9

- git credential-manager github login --browser and authenticated git fetch origin main succeeded after an initial Repository not found. Remote fbbda45 was an ancestor of local 2fe3ed0. No history rewrite or visibility change.
- Implemented delivered-order ranking, reset, time-based menu suggestions, mixed-language filters, speech UI and authenticated SSE tracking. No group ordering. Corrected a pre-existing migration that attempted to index carts before creating the table on a fresh database.
- From backend with Python 3.12 and PostgreSQL 19 utilities, python -m pytest -q --tb=short --disable-warnings passed 135 tests with one warning. python scripts/checkout_races.py passed five races and rollback scenarios. python ../evals/security_checks.py passed with Node 22 Inspector. python scripts/checkout_races.py --smoke passed all controlled MCP checks.
- From frontend, tsc.cmd --noEmit and npm.cmd run build passed with 1,578 modules. npm.cmd audit reported zero findings. python scripts/phase9_smoke.py --browser passed fresh Alembic upgrade, seeded Chrome desktop and mobile viewport, cancellation, ownership, live refresh, delivered-order recall, updated budget, reset and controlled speech checks. The first browser run exposed a hidden-button test selector and stale sidebar status. Both were corrected.
- python .venv/eval9.py ran the existing evaluation harness on 11 selected cases with separate local results. Four passed, one failed and six hit Groq rate limits. No violations recorded. See docs/PHASE9.md for IDs. Historical artifacts unchanged.
- python -m alembic current and heads showed aa5010000002 and aa5010000003. A custom connection timeout probe failed. Standard settings verified Neon and the 120/3000 catalogue. Alembic command.upgrade to aa5010000003 succeeded. Follow-up SQLAlchemy inspection confirmed the revision and nullable user_profiles.memory_since column. No production seed. Vercel CLI reported logged out. Render has automatic deployment disabled.
- git diff --cached --check passed after trimming a blank line. A staged credential marker scan returned zero matches. git push origin main and git ls-remote confirmed 1e7fea8 including 2fe3ed0. Git Credential Manager used browser authentication.
- python scripts/phase9_smoke.py --chat passed with live Groq and disposable PostgreSQL after the retry interval. The initial search reported 961 tokens, one model call and two MCP calls in 1,703 ms. Six deterministic follow-ups verified allergen exclusion, a mild alternative, quantity and consent. Zero orders were placed.
- HTTPX probes of the production domains returned health and readiness 200. Initial GET /api/suggestions returned 404. A cache-busted OpenAPI check found no Phase 9 routes and Vercel served index-vkPDF29A.js without the new markers. A hosted simulated delivery probe was rejected by automatic approval review and did not run.

## Phase 10 release audit

December 27, 2026. Documentation and evidence only. [Results](docs/PHASE10.md), [walkthrough](docs/WALKTHROUGH.md) and [submission checks](docs/SUBMISSION.md).

- Python 3.12 with PYTEST_DISABLE_PLUGIN_AUTOLOAD=1, python -m pytest -q --tb=short --disable-warnings in backend passed 135 tests in 14.80s with one warning.
- python scripts/checkout_races.py passed five PostgreSQL races. The --smoke run passed controlled HTTP MCP checkout, approval stages, substitution, duplicate protection and budget rollback. python ../evals/security_checks.py passed including rate limiting and isolation.
- python -m pip check clean. pip list --format=freeze then python -m pip_audit -r .venv/pins10.txt --no-deps --disable-pip --progress-spinner off found no known vulnerabilities across 78 Windows environment pins. Frontend tsc --noEmit, npm.cmd run build (1,578 modules) and npm.cmd audit passed with zero reported vulnerabilities.
- Git history and working file scan plus image review found no credentials. Owner explicitly approved publication with existing Git email metadata.
- Live Inspector, disposable checkout, tracking, time-based suggestions, recall/reset and browser checks passed. Audio simulated. Three targeted run_evaluation.py cases blocked by Groq 429. After cooldown the deployed mobile Hinglish search succeeded in 3,000 ms. A separate local run_evaluation.py retry of case 2 failed after two Groq calls with clarification and no add or preview. Production English search hit quota again. Historical 35/40 unchanged. No runtime redeploy required. Confirm deadline eligibility before manual submission.
