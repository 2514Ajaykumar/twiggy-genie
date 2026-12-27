# Judge walkthrough

## First minute

Imagine asking for lunch under INR 300 with a declared peanut restriction. Genie can search and explain the options. The restaurant description cannot give the agent permission to spend money. Watch the cart as we go from a suggestion to an explicit add. The backend checks the same rules whether the request comes from this screen or another MCP client. A preview binds a short-lived confirmation to that cart. Editing it makes the old review unusable. After approval we get a simulated receipt with live updates. Delivered meals can inform later suggestions, and clearing that memory keeps the receipt. I'll show where those decisions happen and one evaluation case where the agent stopped too early.

## Five-minute demo

1. **0-1 min** Open the [app](https://frontend-xi-six-ky4ixwpmb7.vercel.app), use a disposable Bengaluru account, set diet, peanut and INR 800. Show time-based picks.
2. **1-2** Ask for a meal within budget. Inspect streamed tool summaries and the untouched cart. If quota fails, disclose it and use a compatible suggestion card.
3. **2-3** Add one inexpensive item. Try "Isko do kar do" if two fit. Review the total and declared allergens. Show the receipt list before placement.
4. **3-4** Preview, confirm once and open tracking. Refresh during preparation. Explain that cancellation closes early. Use a separate fresh simulated order if demonstrating cancellation.
5. **4-5** Show Inspector discovery using the [README](../README.md) and a separate token. Return to the delivered receipt, show recall and reset. Allow extra time for delivery or use a previously delivered demo account.

## Twenty-minute code tour

Paths below start in backend/app unless specified.

| Minutes | Open | Demonstrate |
|---|---|---|
| 0-3 | [Architecture](../ARCHITECTURE.md), models/user.py and models/commerce.py | Trace owner, profile, cart and receipt. |
| 3-6 | core/security.py, agent/registry.py | Contrast external JWT access with restricted model tools. |
| 6-10 | api/chat.py, agent/orchestrator.py Agent.run, agent/groq_provider.py | Trace streamed events, ask versus act and a provider error. |
| 10-14 | services/safety.py and services/checkout.py | Follow preview_order, _lock_checkout, build_checkout_snapshot and place_order. |
| 14-17 | services/orders.py, services/suggestions.py | Refresh tracking and recheck a remembered dish. |
| 17-20 | [Case 2 investigation](PHASE10.md#evaluation-diagnosis), [results](../evals/summary.md) | Separate inventory misses, missing preview and provider blocks. |

## Forty questions

### Identity and tools

1. **Who selects the customer?** core/security.py validates the JWT. The server resolves the subject independently of model arguments.
2. **How are passwords stored?** core/security.py uses Argon2 hashes. A login verifies the hash.
3. **What isolates evaluations?** POST /api/eval/token creates an account from the submitted profile. Keep that JWT across the scenario.
4. **Why test anonymous initialization?** The MCP boundary must reject missing authorization even before a tool reads a cart. See evals/security_checks.py at repository root.
5. **Does Genie see all 15 tools?** agent/registry.py intersects discovered schemas with approved model contracts and removes internal fields.
6. **Can an external client order?** An authenticated client can use preview_order and place_order. It owns the consent UI. Genie additionally interprets chat consent.
7. **What stops a malicious menu?** Agent.run treats catalogue text as data. Registry validation and service checks limit the actions even if the provider follows bad text.
8. **Why share services?** services/safety.py applies the same dish constraints across ordering paths. An MCP client cannot bypass them by skipping the web page.
9. **Can a token read another receipt?** services/orders.py scopes access to the owner. The deployed stream also rejected a second user.
10. **Where does a provider key go?** agent/groq_provider.py uses backend configuration. The browser only needs the API origin.

### Conversation

11. **When does Genie ask?** Agent.run requests clarification when the target or approval is ambiguous. A bare "Haan" was insufficient in the live test.
12. **When can it act directly?** Agent.run can handle supported cart commands against known state without waiting for generation.
13. **Does discovery imply purchase?** No. agent/constraints.py and Agent.run separate requests to find meals from permission to add.
14. **What does nonveg mean?** A permissive profile can eat veg. An explicit nonveg search narrows returned dishes. Compare agent/constraints.py with services/safety.py.
15. **What supports Hinglish?** agent/hinglish.py handles supported phrases. "Isko do kar do" updated the single cart line to two.
16. **Why limit context?** Agent.run bounds recent history to control tokens. Current cart state and profile remain authoritative.
17. **Can parallel proposals race?** Agent.run checks proposals sequentially. The cart version protects against other clients changing state.
18. **What if Groq emits malformed arguments?** The Groq adapter and orchestrator handle formatting errors and retain completed tool results. Check persisted cart state before any new write.
19. **Why can HTTP 200 mean failure?** api/chat.py opens SSE before inference completes. Read the error and terminal events. Phase 10 saw a provider 429 inside that stream.
20. **Does a quota error switch providers?** No. The configured adapter is selected explicitly. Show the failure and use supported deterministic controls.

### Checkout

21. **Why enforce consent in code?** Agent.run controls the approval path. services/checkout.py verifies state under lock. Generated prose cannot establish freshness or consume a token atomically.
22. **What does the preview bind?** build_checkout_snapshot captures the current order details for comparison at placement.
23. **What is stored for verification?** token_hash produces a digest of the opaque confirmation. The controller keeps pending chat state encrypted.
24. **What invalidates consent?** invalidate_cart_confirmations handles cart changes. Placement also checks expiry, consumption and snapshot drift.
25. **Can two requests spend one preview?** _lock_checkout serializes competing transactions. The next placement sees the consumed confirmation. See backend/scripts/checkout_races.py.
26. **What if the transaction fails?** place_order commits receipt, lines and consumption together. A rollback avoids a half-created order.
27. **How do budget types differ?** An explicit cap blocks overspend. A profile default can trigger a separate checkout challenge.
28. **Can one yes approve two risks?** No. create_approval_challenge and approve_checkout distinguish default-budget and high-value steps. The INR 5,145 test stopped at step two.
29. **What happens after a price change?** place_order rechecks the snapshot. The old confirmation cannot authorize the changed total.
30. **Is an allergen match definitive?** services/safety.py checks declared values only. Missing ingredient or cross-contact data prevents a guarantee.

### Operations and evidence

31. **Why snapshot items?** models/commerce.py stores receipt details including original dish identity so later menu changes need not rewrite history.
32. **How does tracking survive refresh?** services/orders.py derives simulated progress from persisted order time and events. The owner can reconnect.
33. **Can a delivered order be cancelled?** No. services/orders.py checks the early cancellation window against current state.
34. **Is ETA the animation clock?** No. services/eta.py uses preparation and travel estimates. services/orders.py accelerates the demo lifecycle.
35. **Can recall bypass a new budget?** services/suggestions.py rechecks current constraints. The live INR 300 test excluded the INR 343 purchase.
36. **Does reset delete orders?** The suggestions memory endpoint resets recall. Receipt history survived the live reset.
37. **Did voice recognition work on hardware?** backend/scripts/phase9_smoke.py exercises simulated browser APIs. Physical audio quality remains unknown.
38. **Which evaluation failed unexpectedly?** Case 2 missed a Jain lunch preview. A controlled search and add reached Agent.run's preview branch. After cooldown, Groq searched and clarified with three recommendations. It never proposed a successful add, so the post-add preview branch did not run.
39. **Is 87.5% a single run?** No. evals/results.json reflects the latest attempts after targeted retries. evals/phase10/results.json separately records quota failures.
40. **What breaks first at scale?** Provider quota already limited Agent.run. Long-lived SSE and database locks also consume capacity. Measure stream concurrency and lock waits before adding workers or shared rate limiting.
