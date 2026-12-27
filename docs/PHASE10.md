# Release audit - December 27, 2026

## Production evidence

Fetched main was ea0deae. GitHub comparison with cceeb09 showed only documentation differences. Vercel reported success for ea0deae. Public index-BDcLo5v-.js and index-DlzCgOdf.css matched the production-origin build byte for byte. The latest successful Render record found was 72a2bcd. Only four documentation files differed from main. Health does not attest a SHA. Public OpenAPI included suggestions, memory and order events. Health and readiness returned 200 and CORS accepted the permanent Vercel origin for evaluation and chat.

Disposable accounts and simulated orders on live HTTPS services gave these individual observations.

- Signup, login and profile each returned 200. Vegetarian conflict, declared peanut and explicit budget each returned 422. Another account could neither read the owner's cart nor place its preview.
- INR 5,145 returned 409 for DEFAULT_BUDGET and, after approval, 409 for HIGH_VALUE. Withheld second approval and cleared cart without ordering. Both approvals through placement passed locally. A separate live checkout produced one receipt. Replay returned 409 and cancellation returned 200.
- Authenticated SDK initialization took 563 ms. Search took 323 ms, returned 20 nonveg dishes and left the cart empty. Inspector 1.0.10 rejected anonymous access, listed 15 typed tools including all eight required names and called view_cart with a JWT.
- Adapted backend/scripts/phase9_smoke.py to deployed origins and longer timeouts. Cancelled one order. Another progressed from accepted through preparing and out for delivery to delivered across refresh. Anonymous and other-user tracking failed. Time-based picks and delivered D0001 recall worked. Median spend was INR 343. An INR 300 cap was rechecked. Memory stayed isolated and reset preserved receipts.
- Hinglish add and "Isko do kar do" changed INR 343 to 686. "Haan, order kar do" prompted review. "Haan" alone prompted clarification. Zero orders. Chrome passed overflow checks at 1440x900 and 390x844. Simulated Hindi recognition produced editable "Confirm order" without sending. Denial fallback and speak/stop callbacks worked. No physical audio test.
- Free-form nonveg search took 2,156 ms to an SSE error despite HTTP 200. Groq returned 429, no usage, no cards and no mutation. SDK reported 0/100 daily requests left and Retry-After 864 seconds. [Earlier successful Groq checkout](PHASE8.md) used six calls and 7,474 input / 479 output tokens.

After cooldown, mobile Chrome streamed a live Hinglish spicy veg search under INR 300. Three cards, openai/gpt-oss-20b, one model call, two tools, zero errors or violations, 1,495 ms server and 3,000 ms browser. Cart and orders stayed empty. A subsequent English nonveg search hit quota again in 1,312 ms with no changes. Sustained inference availability remains unverified.

## Evaluation diagnosis

Matched IDs, prompts, profiles and expectations for all 40 saved cases. No grading or dataset edits. Historical latest attempts passed 35, failed five and blocked zero. No premature placements in 40, six of six clarifications and five of eight ordering successes. Mean tools 2.25, mean model calls 1.175, mean latency 1,889.4 ms, p95 3,157 ms. Tokens 51,670 in and 2,461 out, estimated USD 0.009670 for those attempts.

Phase 9 sampled eleven with four passes, six blocks and one failure. Phase 10 selected cases 2, 4 and 5 through run_evaluation.py and stopped on quota. [All three blocked](../evals/phase10/results.json) after view_cart with no orders. Zero usage fields represent missing usage. Neither subset replaces the baseline.

Case 2 requested a light Jain lunch in Mumbai. Phase 9 missed a preview. Replayed with a controlled provider proposing a valid search and single add against seeded PostgreSQL, FastAPI and real HTTP MCP. Agent.run recognized "get me", called preview_order after the successful add and left one item with zero orders. [Fresh case 2 retry](../evals/phase10/preview/results.json) after cooldown reproduced the failure in 2,547 ms with two model calls and 2,274 input / 216 output tokens. Only view_cart and search_restaurants ran. The agent recommended D1836, D1833 and D1848 and clarified. No add occurred, so the controller never reached its post-add preview branch. Zero orders or violations. This is a real scoring miss. The trace does not prove why the model stopped there. Automatically choosing from three options would change customer intent handling, so no runtime change was made.

Catalogue joins confirmed no matches for 5, 15, 20, 29 and 34. Controlled replay explained that no dishes matched the restrictions and asked whether an alternative was wanted. No cart changes or silent relaxation occurred. The offer was generic without concrete substitutes. These remain historical failures.

## Local checks

See [command log](../PROGRESS.md#phase-10-release-audit). Security checks used disposable PostgreSQL in production mode. The sixteenth chat request returned 429. Expiry, isolation, seven declared allergens, explicit budgets, changed pricing, closed restaurants, tracking, cancellation and untrusted description and query tests passed.

Scanned working files and reachable Git objects against configured secret values, credential patterns, key material and risky filenames. Reviewed images and flagged examples, fixtures and generated test configuration. No actual credentials, private tokens, dumps, customer records or sensitive logs found. Two non-noreply Git author addresses remain by explicit owner approval. Scans cannot rule out every encoded secret or unknown vulnerability.

## Inspector CLI reproduction

From backend in PowerShell with Node 22 and the development environment installed, keep shell tracing off.

```powershell
npm.cmd install --prefix .venv/inspector --ignore-scripts @modelcontextprotocol/inspector@1.0.10 --no-fund
Set-Location ../evals
@'
import security_checks as sc, httpx
sc.base = "https://twiggy-genie-api-j9mr.onrender.com"
profile = dict(diet="veg", allergens=["peanut"], city="Hyderabad", budget=500)
sc.inspector(httpx.post(sc.base+"/api/eval/token", json=profile, timeout=90).raise_for_status().json()["token"])
'@ | ../backend/.venv/Scripts/python -
```
