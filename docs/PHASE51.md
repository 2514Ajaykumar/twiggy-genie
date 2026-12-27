# Phase 5.1 verification

## Provider access

The configured key was present. With google-genai 1.56.0, discovery listed gemini-2.5-flash in 827 ms. Basic text generation failed in 154 ms with HTTP 403. The provider attributed this to the free tier being unavailable for the configured project and requiring billing. No retry followed. Function calling, continuation, streaming, token usage and live scenarios A through G remain unverified. There is no successful Gemini version, task score, cost, token count or real-model latency to report.

A project owner can review [Google AI Studio billing](https://aistudio.google.com/billing) and authorize billing for the correct project, or provide an authorized key from a project that already has generation access in backend/.env. Restart the service after changing credentials. Run the diagnostic once before live smoke testing. No billing, credential, provider, SDK or production database configuration was changed.

The script uses fixed diagnostic prompts without customer data. It disables automatic function invocation and SDK retries, returns only sanitized classifications, checks a synthetic numeric tool result, and records usage if returned. A failure stops later stages. Failure categories distinguish billing, credentials, model access, quota, unsupported requests, transport and unexpected client failures.

## Performance results

[Individual samples and per-tool durations](phase51-timings.csv) use milliseconds. Each batch has three fresh evaluation users. A turn sends the same vegetarian, peanut-excluding, spicy meal request under Rs.300 within 30 minutes, followed by an explicit confirmation. The tests verify no earlier order, one order afterward and the matching total. Only the provider is controlled. Requests cross HTTP, FastAPI, authenticated MCP, SQLAlchemy and PostgreSQL. There is no inference latency in these numbers.

| End-to-end interval | Neon before | Neon after | Temporary local PostgreSQL after |
|---|---:|---:|---:|
| First preview | 34.994 s | 15.000 s | 1.493 s |
| First confirmation | 23.231 s | 9.444 s | 0.278 s |
| Warm preview mean | 32.554 s | 12.334 s | 0.206 s |
| Warm confirmation mean | 25.291 s | 7.968 s | 0.104 s |
| Warm first tool event, preview | 7.619 s | 2.012 s | 0.044 s |
| Warm first tool event, confirmation | 8.464 s | 3.145 s | 0.052 s |

Warm preview improved 62.1% and confirmation 68.5%. The first preview starts with a disposed pool and cold schema cache after account setup. First confirmation follows that preview. This is not a measurement of Neon waking from suspension. Warm means average the next two independent flows. They are too few to infer production percentiles. Phase 5's 39 s and 24 s were single producer timings before the redirect change. These comparisons use a new matched baseline, measured from HTTP submission through SSE completion including persistence.

### Warm Neon breakdown

Timings overlap. For example, MCP calls include authentication, pool checkout and queries. Do not sum these columns to estimate end-to-end time.

| Instrument or operation | Preview ms | Confirmation ms |
|---|---:|---:|
| JWT and locked active-user/profile lookup | 554 | 573 |
| Conversation load, admission checks and context | 286 | 274 |
| Conversation persistence including any checkpoint | 1480 | 2259 |
| All MCP active-user lookups | 1884 | 1127 |
| Pooled connection acquisition, inclusive | 0.75 | 265 |
| MCP setup excluding initialize | 0.3 | 0.55 |
| MCP initialize | 337 | 297 |
| Discovery | cached | skipped |
| All SQL cursor executions | 10140 | 7037 |
| SQL statement count | 27 | 21 |
| view_cart | 2063 | skipped |
| search_restaurants | 1563 | skipped |
| add_to_cart | 2993 | skipped |
| preview_order | 2226 | skipped |
| Inside checkout preview service | 1914 | skipped |
| Local approval binding checks | under 0.1 | under 0.1 |
| place_order | skipped | 3704 |
| Inside checkout placement service | skipped | 3390 |
| ASGI stream sends | 8.45 | 2.95 |
| Controlled provider steps | 3 | 0 |

The first preview opened a database connection in 1703 ms and discovered schemas in 297 ms. The first confirmation opened an additional connection in 1975 ms. The CSV records physical connection setup under connect, SQLAlchemy pool checkout under pool, elapsed initialization under initialize, and first non-message_start SSE receipt under first. The admission field is time to the client receiving message_start. ASGI sends measure application write time only. Empty fields indicate absent or uninstrumented operations. The original owner timer only measures selected ORM lookups. The optimized load timer covers a larger admission interval. Model generation durations are available under message_done.metrics.model_ms when a provider runs.

Remote SQL calls dominate this path. Per-turn SQL counts fell from 52 to 27 for warm preview and 41 to 21 for confirmation. Warm loopback setup fell below 1 ms after reusing TLS configuration. The local comparison used all 120 restaurants and 3,000 dishes. It strongly suggests testing application placement close to Neon before further application changes. It does not isolate network delay from server configuration and workload. The remote deployment targets of 8 s preview, 3 s confirmation and consistent first useful events within 2 s remain unmet.

## Changes and safeguards

- One authenticated MCP session per turn was already present. Discovery now runs only for model steps. Cache only the app's static allowlisted schemas for five minutes, keyed by base URL, protocol and server version. Invalidate on restart or key change. The cache returns copies. Never use this cache for role-dependent tool lists.
- Loopback HTTP uses the official SDK client factory, a shared verification context and fresh per-turn HTTP clients without environment proxies or redirects. Remote HTTPS retains SDK defaults. Each MCP request verifies identity and loads the active user and profile together. A request-local detached snapshot avoids a duplicate lookup. Checkout refreshes authoritative rows under locks.
- Search context remains limited to 12 matches and three cards. Mutations already return the validated cart. The agent reuses it or requests a fresh view for incomplete results. No eager menu retrieval was added.
- Approval already skipped inference. The controller now avoids discovery and an extra cart read. Its encrypted snapshot supports initial checks. MCP still verifies the locked active cart, profile, confirmation, fingerprint, expiry and approvals. Combined edit messages follow the ordinary edit path. An uncertain placement still checkpoints and reconciles without resubmission.
- The configured Neon endpoint uses a pooler. SQLAlchemy retains five connections and ten overflow slots, with LIFO reuse. Idle connections are probed after ten seconds. Recently returned connections may fail if disconnected inside that window. Failures propagate without replaying mutations. Authentication uses autocommit only for a single read. Transactional writes keep their original commit boundaries. No index migration was justified by these measurements.
- Admission locks the user before the separate concurrency check. Duplicate, rate and active-turn checks share a statement. Versioned updates replace persistence readbacks. Cart/profile locks precede confirmation consumption to avoid inverted lock order. Dish snapshot locks are batched and ordered.

## Correctness and limits

The temporary PostgreSQL 16 cluster uses loopback, a generated SCRAM password and its own data directory. Each racing worker has a distinct PostgreSQL backend PID, a barrier and transaction timeout. The tests read committed state afterward. Normal preview invalidates the previous token, so one test explicitly creates a second independently valid binding in the temporary cluster to exercise the stronger case.

| Race or fault | Verified result |
|---|---|
| Same confirmation | One order and one consumed response |
| Different valid confirmations for one cart | One order and an unavailable cart for the other request |
| Quantity update versus placement | Update won in the observed race, stale confirmation and zero orders |
| Profile update versus placement | Profile version advanced, stale confirmation and zero orders |
| Failure after order-item insert | No order, item or status residue, unconsumed token and intact active cart |

These are tested interleavings, not a proof of all schedules. No destructive testing ran against Neon. The controlled-provider Neon smoke verified Rs.92 and Rs.2805 placements, tracking, separate default-budget and high-value approvals and ownership rejection. The redirected PowerShell invocation returned shell status 1 despite the Python success marker and normal server shutdown. The independent temporary-cluster smoke passed with exit 0 including rollback, replacement and duplicate protection. The 15 MCP tools were discovered. The Python suite passed 88 tests with one Starlette/AnyIO deprecation warning. TypeScript checking and production build passed. No frontend changes were made.

## Optional provider plan

If switching is authorized later, one candidate is OpenAI's Responses API with a server-only OPENAI_API_KEY and a separately configured tool-capable model. Check account access and usage rates before enabling it. Input and output tokens can incur charges. Implement the existing stream protocol, translate the request context and JSON schemas in the adapter, preserve call IDs when returning tool results and map deltas, usage and errors. Keep the existing MCP gateway and approval controller. Run the same diagnostics and acceptance scenarios before selecting it. No alternative SDK, fallback traffic or production mock has been introduced.

## Reproduction

From the repository root in PowerShell, with the backend environment already configured, run the following. Neon benchmark and smoke commands create evaluation identities and simulated orders. The PostgreSQL scripts require initdb and pg_ctl on PATH. Run each server script separately. Ports 8016, 8019 and 8022 are loopback test ports.

```powershell
Set-Location backend
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
.\.venv\Scripts\python.exe scripts\provider_diagnostic.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe scripts\checkout_races.py
.\.venv\Scripts\python.exe scripts\checkout_races.py --smoke
.\.venv\Scripts\python.exe scripts\checkout_races.py --benchmark
.\.venv\Scripts\python.exe -u scripts\benchmark.py
$env:CONTROLLED_SMOKE_PORT='8021'
.\.venv\Scripts\python.exe -u scripts\chat_mcp_smoke.py
Set-Location ../frontend
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run build
```

Once the diagnostic succeeds, use the normal backend on port 8000 and run the existing live smoke script from backend with .\.venv\Scripts\python.exe scripts\genie_smoke.py. Verify outcomes individually. The benchmark is a measurement harness and cannot establish real model task success.

## File inventory

- Backend agent and API changes in app/agent/orchestrator.py, app/agent/provider.py, app/api/chat.py, app/api/dependencies.py and app/api/profile.py.
- Infrastructure and checkout changes in app/db/session.py, app/mcp/auth_context.py, app/mcp/client.py, app/mcp/middleware.py, app/mcp/server.py and app/services/checkout.py.
- Diagnostics and tests in scripts/provider_diagnostic.py, scripts/benchmark.py, scripts/checkout_races.py, scripts/chat_mcp_smoke.py, tests/test_provider_diagnostic.py and tests/test_agent.py.
- Documentation in README.md, ARCHITECTURE.md, PROGRESS.md, docs/PHASE51.md and docs/phase51-timings.csv.
