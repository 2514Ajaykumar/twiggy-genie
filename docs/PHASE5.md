# Phase 5 verification and walkthrough

## Scope and outcome

Genie is the protected default experience. It includes history, starter prompts, streaming suggestions, constraint chips, catalogue cards, tool details, editable cart, budget meter, declared-allergen Safety Passport, review and challenge cards, and order tracking. The existing discovery and checkout remain at /discover. See [startup instructions](../README.md), [architecture](../ARCHITECTURE.md), [HTTP protocol](API_CONTRACT.md) and [security limits](SECURITY.md).

Google's model list included gemini-2.5-flash. The ignored backend environment was changed from gemini-helium to that Flash identifier. The official google-genai package is pinned to 1.56.0. Every actual generation probe returned HTTP 403. Google reported that the free tier is unavailable for this project and billing is required. The access check also failed for gemini-3.1-flash-lite and gemini-flash-latest. Billing was not changed. There is no successful live model version, provider token count, task success rate or cost measurement.

The real Gemini smoke script exercised the chat route against the local server and Neon. Scenario A stopped after view_cart (6,141 ms) and one denied provider request (15,359 ms producer time). No order existed before approval. B had no cart item to change and required clarification. C could not generate a substitution. D took the deterministic clarification path without a model call. E could not generate the high-value cart. F returned a focused clarification without a model call. These are incomplete live scenarios. Rerun with an enabled project.

## What was actually exercised

| Check | Observed outcome |
|---|---|
| Python regression and security suite | 73 passed, 1 Starlette/AnyIO deprecation warning, 8.67 s. Includes original 24 tests. |
| Dependency consistency | pip check found no broken requirements. |
| PostgreSQL | Both migrations applied. Current revision and head are aa5010000002. |
| Controlled provider, real MCP and Neon | 15 tools discovered. One Rs.92 order after explicit text confirmation. Tracking returned PREPARING. A different user received 404 for the conversation. |
| Combined thresholds | Rs.2805 order required initial review, DEFAULT_BUDGET and HIGH_VALUE responses. No order existed between challenges. Final tracking returned PREPARING. |
| Live cart and concurrency | Over-limit replacement rejected, original items unchanged, eligible replacement committed, oversized quantity rejected. Two simultaneous identical submissions produced one 200 and one 409. |
| Frontend | TypeScript and Vite production build passed, 1577 modules. |
| Headless Chrome | Desktop and mobile welcome, collapsed navigation, Escape, cart drawer and streamed clarification verified with an isolated evaluation user. [Desktop](screenshots/genie.png), [mobile](screenshots/genie-mobile.png), [clarification](screenshots/genie-clarification.png). |

## Controlled-provider measurements

These timings include loopback MCP and remote PostgreSQL. Each preview used view_cart, search_restaurants, add_to_cart, view_cart and preview_order. Controller turns used view_cart and place_order, plus approve_order on each challenge response. MCP discovery runs outside the tool count. Timings are observations from one run before the redirect optimization, not latency targets.

| Turn | Controlled model steps | Tool calls | Producer ms | Result |
|---|---:|---:|---:|---|
| A preview | 3 | 5 | 39015 | Review, no placement |
| A confirmation | 0 | 2 | 23953 | dc9a67cb-31d9-4db2-828c-38d739e4a0cd |
| E preview | 3 | 5 | 38781 | Review |
| E confirmation | 0 | 2 | 20219 | Default-budget challenge |
| E overrun approval | 0 | 3 | 26485 | High-value challenge |
| E high-value approval | 0 | 3 | 36515 | f5aa2765-a79c-43c8-a64f-d84142dc1d0d |

The separate live cart smoke measured 12,166 ms for rejected replacement and 6,542 ms for successful replacement. Real MCP/Neon latency remains substantial. Token usage is recorded only when returned by Gemini. The event stream reports actual model/tool counts, usage records, latency, tool errors, detected policy conflicts and confirmed order references. The 40 supplied intents were inspected. No evaluation score is claimed.

## Reproduction

Use the [two startup terminals](../README.md#phase-5-local-setup). Run the following in a third PowerShell terminal from the repository root. Smoke scripts create fresh evaluation accounts. The two checkout scripts can create simulated orders. The controlled test starts a separate process-local application on port 8016. The browser check requires installed Chrome, a frontend production build using same-origin API routing, and the optional Playwright Python package.

```powershell
Set-Location backend
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic heads
.\.venv\Scripts\python.exe scripts\chat_mcp_smoke.py
$env:SMOKE_URL='http://127.0.0.1:8000'
.\.venv\Scripts\python.exe scripts\cart_mcp_smoke.py
.\.venv\Scripts\python.exe scripts\genie_smoke.py
Set-Location ../frontend
npm.cmd run build
Set-Location ../backend
.\.venv\Scripts\python.exe -m pip install playwright==1.55.0
.\.venv\Scripts\python.exe scripts\genie_browser.py
```

## Seven walkthrough questions

1. **What can Gemini execute?** The provider returns proposed calls. Discovery intersects MCP tools with typed local contracts. Python validates arguments, adds trusted guards and executes sequentially. Checkout credentials and approval tools stay outside the declarations.
2. **What keeps a follow-up under budget?** PostgreSQL holds the request limit. The agent merges recognized restrictions with the live profile and cart. The MCP cart transaction checks the proposed total after flushing and rolls back violations.
3. **How does a swap avoid losing the original meal?** replace_cart_item locks the cart, verifies the new dish and restaurant, updates one row and validates the resulting cart before commit.
4. **How does consent work?** A new versioned submission must contain the matching button nonce or an exact affirmative message. The controller checks expiry, profile, cart identity, version and total. The checkout service independently verifies its fingerprint.
5. **What if a cart exceeds both thresholds?** Each challenge needs a separate interaction. Default approval stays bound to the current fingerprint while the high-value challenge runs. Exactly Rs.2000 does not cross the high-value threshold.
6. **What happens when placement times out?** An encrypted checkpoint exists before the call. The controller asks checkout_status for the original order ID. It does not submit another placement automatically.
7. **How can an evaluator reproduce the browser path?** Issue an isolated evaluation JWT, create a conversation, post versioned user turns, parse SSE and advance only the tested consent stages. Record message_done metrics and check persisted orders. Use the live provider for task scoring.

## Files

- New backend modules under app/agent are constraints.py, orchestrator.py, provider.py and registry.py. Additional files are app/api/chat.py, app/models/chat.py, tests/test_agent.py, scripts/genie_smoke.py, scripts/chat_mcp_smoke.py, scripts/cart_mcp_smoke.py and scripts/genie_browser.py.
- Backend changes include requirements.txt, alembic/env.py, revisions aa5010000001 and aa5010000002, app/main.py, app/core/config.py, app/core/preferences.py, app/api/cart.py, app/mcp/client.py, app/mcp/middleware.py, app/mcp/server.py, app/models/commerce.py and app/services/checkout.py.
- Frontend files are src/App.tsx, src/api.ts, src/Genie.tsx and src/genie.css. Documentation includes .env.example, README.md, PROGRESS.md, ARCHITECTURE.md, docs/API_CONTRACT.md, docs/SECURITY.md, this report and three screenshots.

## Limits

Production readiness is unverified. Outstanding work includes successful Gemini generation and end-to-end conversation quality, production streaming proxy and CORS validation, public MCP and Inspector testing, dedicated simultaneous placement testing, operational latency tuning and independent security review. Local development lacked a configured JWT_SECRET and used the existing process-local signing fallback. Configure a stable secret before running multiple workers. Arbitrary dietary language and exclusions cannot be comprehensively inferred from names and declared fields. The optional learned taste memory was deferred. The chat duplicate test covers request admission, not competing checkout transactions. The checkout and browser smokes were point-in-time runs during implementation. Later guard and presentation edits were covered by regression tests and the build.
