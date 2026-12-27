# Phase 8 release record

The initial local checkpoint preceded deployment. See the public checks below for current evidence. The owner subsequently created the private GitHub repository. The owner subsequently deployed the services. See [release instructions](DEPLOYMENT.md).

## Evidence

- Reproduced 64 pip-audit rows across six installed Python packages. [41 unique advisory pairs](DEPENDENCIES.md) include one critical, 20 high, 17 moderate and three low. OSV metadata supplied severity, with one CVSS 3.1 vector scored as 7.0. Patched PyJWT 2.15.1, cryptography 51.0.1, MCP 1.30.0, Starlette 1.11.2, pytest 9.2.0 and local Black 26.12.0. FastAPI moved to 0.168.5 for compatibility. Black is an optional development formatter. Repeated pip-audit on 77 installed pins found zero known vulnerabilities. pip check and frontend npm audit passed. Dependency scanning cannot guarantee security.
- Alembic current matched head aa5010000002 before and after controlled upgrade. Neon us-east-2 contained exactly 120 unique restaurants and 3,000 unique dishes, exact original ID sets and zero orphan dishes. Seed ran twice in a disposable cluster with stable counts. No production seed or destructive checks.
- Rechecked the five historical failures against all official dishes joined to open restaurants in the requested city. IDs 5, 15 and 29 had no matching local paneer or chicken biryani. IDs 20 and 34 had no qualifying dessert in Mumbai or Hyderabad after profile and INR 150 filtering. Dessert categories rely on names because the source has no category field. Phase 7 remains 35/40.
- 113 backend tests passed with one warning. Five isolated PostgreSQL race and rollback checks and the controlled-provider HTTP MCP smoke passed. Official Inspector CLI 1.0.10 rejected anonymous access, discovered 15 object schemas and called view_cart on local /mcp. Production-mode security checks passed for account isolation, consent, declared allergens, price, budgets, rate limits, origin, untrusted descriptions and quoted input. New tests cover shared quotas, concurrent saturation, oversized and chunked bodies and production origins.
- The local release entrypoint passed health, readiness, exact Hyderabad token shape, allowed CORS, simulated Render Host, authenticated MCP initialization and rejection of a foreign Origin. Authentication tokens remained in memory. These were local HTTP tests. External TLS, forwarding behavior, SSE buffering and domain routing still need real services.
- Frontend TypeScript and production build passed with 1,577 transformed modules. Bundle marker scan found no tested server credentials or development API URL. No visual components changed.
- Initial Git history had zero commits and no remote. Git ignores local credentials, virtual environments and installed frontend dependencies. A candidate-file marker scan flagged only a generated temporary database URL template in checkout_races.py. No committed secret was found. Review staged changes and check hackathon repository timing before upload. No history rewrite or visibility changes.
- The [Phase 7 baseline](../evals/summary.md) measured 1,889.4 ms mean and 3,157 ms P95 across local scenarios. A public comparison requires actual endpoints. Do not treat local timings as hosted measurements.

- Built the Linux image locally. Its initial Python audit found 12 rows across six distinct pip 25.0.1 advisories omitted by ordinary pip freeze. The Dockerfile now upgrades pip to 26.2 before installing dependencies. The rebuilt image imported the application as UID 10001 under Python 3.12, included all seven declared allergen categories and contained no .env under /srv. The full pip list audits returned zero known vulnerabilities across 69 Linux image packages and 78 Windows packages. OS distribution packages were not assessed. Build-time dependency resolution may change, so audit the release image again on rebuild.

## Repeat the expanded dependency checks

Run in backend after building the image from the repository root. Use a fresh PowerShell session for application commands after the audit.

```powershell
.venv/Scripts/python -m pip install --target .venv/audit-tools pip-audit
.venv/Scripts/python -m pip list --format=freeze | Set-Content -Encoding ASCII .venv/all-pins.txt
docker run --rm --network none twiggy-genie:phase8 python -m pip list --format=freeze | Set-Content -Encoding ASCII .venv/image-pins.txt
$env:PYTHONPATH='.venv/audit-tools'
.venv/Scripts/python -m pip_audit -r .venv/all-pins.txt --no-deps --disable-pip --progress-spinner off
.venv/Scripts/python -m pip_audit -r .venv/image-pins.txt --no-deps --disable-pip --progress-spinner off
```

## Public verification before the agent patch

[Frontend](https://frontend-xi-six-ky4ixwpmb7.vercel.app) | [Backend health](https://twiggy-genie-api-j9mr.onrender.com/health) | [Readiness](https://twiggy-genie-api-j9mr.onrender.com/ready) | [Streamable HTTP MCP](https://twiggy-genie-api-j9mr.onrender.com/mcp)

HTTPS returned 200 for the landing page, /app refresh, /health and /ready. Health measured 812 ms then 406 ms and readiness 938 ms. These are individual client timings, not a cold-start benchmark. The eval-token preflight allowed the exact supplied Vercel origin and rejected a foreign origin. The official Hyderabad token request succeeded in 1,734 ms. Anonymous /mcp returned 401. Inspector CLI rejected anonymous access, discovered 15 object schemas and read an authenticated cart. No public account credentials or tokens were retained in the repository.

Headless mobile Chrome loaded the SPA at 390 px and 360 px without horizontal document overflow. The history drawer opened. A fresh evaluation account ordered one chicken biryani through the deployed UI. Streaming responses used text/event-stream. Two Groq openai/gpt-oss-20b calls and four MCP operations reached review in 2,109 ms. No order existed before pressing Confirm. The INR 228 order reached PLACED in 922 ms, tracking took 718 ms and the authenticated REST cancellation returned 200 in 343 ms with status CANCELLED. These single observations include network overhead.

A separate search-only request for a nonvegetarian meal produced three nonveg cards, one unintended cart item and a malformed tool error in 3,406 ms. No order was placed. The reported vegetarian card did not recur in this sample. The local regression uses a deliberately mixed menu.

The fix restricts discovery turns to read-only tools, filters explicit nonvegetarian selections before result limits and checks cards and mutation targets independently of profile permissions. A malformed Groq continuation after a verified cart change refreshes the live cart and stops without retrying any write or granting approval.

## Production retest after the patch

The owner confirmed the permanent Vercel domain. HTTPS health and readiness returned 200. Render allowed the exact production origin on both chat and eval-token preflights. The public MCP tool schema now has nonveg_only, absent before 082e53d. This verifies the feature is live. The public response exposes no Git SHA, so exact build provenance requires Render deployment metadata.

| Check | Observed result |
|---|---|
| Authenticated MCP | 15 tools. Official Inspector rejected anonymous access, listed 15 object schemas and read the authenticated cart. |
| Search intent | An SDK search left the persisted cart empty. The natural-language search also left it empty but failed before model selection, so the full agent path remains unverified. |
| Explicit nonvegetarian selection | All 20 SDK results were nonveg with no declared peanut. A broad search for the same account returned both veg and nonveg. No model-generated cards were available to inspect. |
| Malformed Groq continuation | Local regressions passed. Production could not exercise the continuation because the first provider call failed. |
| Browser Groq retest | The deployed SPA received SSE HTTP 200 with a Groq 401 error on both discovery and ordering. No tokens were reported and no order was submitted. This supersedes the earlier successful AI result for readiness. |
| Direct browser checkout | At 390 px, the exact dish command added one unit and previewed INR 343 in 1,500 ms with zero model calls. No orders existed before confirmation. Explicit confirmation took 1,218 ms, tracking 735 ms and authenticated REST cancellation 1,094 ms. Final status CANCELLED. |
| Safety | HTTP 422 for diet, declared peanut and explicit budget violations. A second account could not see the cart or use the confirmation. An INR 5,145 simulated preview required default-budget and high-value approvals. The second approval was withheld and the cart cleared with zero orders. |

Two client samples measured MCP initialization at 843 and 1,125 ms and search at 356 and 409 ms. These are individual observations, not percentiles. Use the deployment guide to resolve provider authentication before live AI sign-off.

## December 27, 2026 after credential rotation

The Render API passed real Groq streaming through authenticated chat. This supersedes the earlier 401. The local diagnostic also passed text, function calling and continuation. The production probes used HTTP and SSE directly. The browser was not retested.

The exact Hyderabad INR 300 request returned three nonvegetarian cards at INR 270 with no declared peanut and an empty cart (1,800 ms, two model calls, two MCP calls, 2,316 tokens). A repeat added D2943 once. Changing quantity to two triggered clarification and retained one at INR 270. A separate replay of the scenario matched the malformed continuation recovery message and the sequence view_cart, add_to_cart, view_cart. Only one unit persisted.

### Fresh INR 800 checkout on openai/gpt-oss-20b

| Turn | Server ms | Model calls | MCP calls | Reported tokens |
|---|---:|---:|---:|---:|
| Discover | 1201 | 2 | 2 | 2286 |
| Add | 997 | 2 | 3 | 1422 |
| Set quantity to two | 388 | 0 | 2 | 0 |
| Review | 374 | 0 | 2 | 0 |
| Explicit confirmation | 355 | 0 | 1 | 0 |
| Total | 3315 | 4 | 10 | 3708 |

The add turn reported usage for only one of two attempts. The sum covers reported usage and server turn timings only. Zero orders before confirmation, one afterwards. The database receipt matched two D2943 at INR 270 each. Tracking returned 200, replay returned 409 with one order, and cancellation returned 200. Database history showed PLACED then CANCELLED.

Vercel root, Render health and readiness returned 200. The evaluation preflight allowed the production origin and rejected a foreign origin. The exact evaluation token worked with the official SDK. Anonymous MCP returned 401. Initialization, 15 object schemas and view_cart passed. Diet, declared peanut and explicit budget probes returned 422. Another user saw an empty cart and could not use the confirmation. INR 2,160 required additional approval (409). Approval was withheld and no order appeared. Allergen checks depend on dataset declarations only.

## Final Phase 8 browser retest

The local backend configuration matched the ignored environment file. A direct SDK completion using openai/gpt-oss-20b succeeded in 2,359 ms with 78 input and 17 output tokens. The deployed service authenticated separately, with six calls reporting 7,474 input and 479 output tokens across three model-driven turns. The previous 401 did not recur.

Two fresh evaluation accounts used the permanent Vercel frontend in headless mobile Chrome at 390 px. Browser timings include the request through SSE completion. Cancellation used the authenticated REST endpoint. These are individual measurements, separate from the earlier server timings.

| Operation | Elapsed ms | Observed outcome |
|---|---:|---|
| Find a non-vegetarian meal under INR 500 | 5,375 | Three nonveg cards within budget, no declared peanut, empty persisted cart, zero orders |
| Explicit add in the same conversation | 3,016 | One add_to_cart, quantity one, no formatting error or order |
| Order one chicken biryani and preview | 5,750 | One unit at INR 228, zero orders before approval |
| Confirm in the browser | 2,985 | One matching order placed |
| Track in the browser | 5,375 | PLACED |
| Cancel | 1,328 | HTTP 200, CANCELLED |

The normal live add succeeded without needing recovery. A malformed provider response was not forced in production. Nine focused regression tests passed, including controlled recovery without replay. Public behavior supports the earlier patch verification. An exact Render build SHA was not available through public health. Phase 8 verification is complete.
