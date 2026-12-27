# Submission handoff

[Repository](https://github.com/2514Ajaykumar/twiggy-genie) | [Live application](https://frontend-xi-six-ky4ixwpmb7.vercel.app) | [MCP](https://twiggy-genie-api-j9mr.onrender.com/mcp)

## Description

Twiggy Genie turns a meal request into a reviewed, simulated order across six Indian cities.<br>
Its web agent and authenticated MCP server share dietary, declared-allergen and spending checks.<br>
Customers approve the exact cart, follow live delivery updates and control what Genie remembers.

## Final checklist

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

Bonus checks on the deployed app covered time-based recommendations, Hinglish quantity changes and simulated voice controls. Physical audio is unverified. All orders are simulations. Allergen checks only cover declared values. [Evidence and limitations](PHASE10.md).

## Eligibility and release decision

GitHub returned created_at 2026-12-27T05:38:35Z (11:08:35 IST). This is after the December 21 unlock. The [rules](https://acciojob.com/aiopen/rules) give December 26 at 23:59 IST as the cutoff, before this repository existed. The [event page](https://acciojob.com/aiopen) lists December 27. Confirm acceptance for this creation and submission time with the signed-in portal or organizer. Preserve the response.

Hold submission until eligibility is confirmed. Check anonymous access and Groq quota again before the demo. Submit manually. Never include a JWT or API key.

## Through January 31, 2027

- [ ] Before submitting, open all three links signed out and initialize MCP with a fresh evaluation token.
- [ ] Check the Vercel production alias, Render health and readiness daily and before judging. Allow for cold starts.
- [ ] Check database retention, free usage limits, expiry notices and Groq quota weekly and before the demo.
- [ ] Keep the repository and endpoints available through January 31. Recheck CORS, login, streamed search and a simulated receipt after any configuration change.
- [ ] If a check fails, use the [deployment runbook](DEPLOYMENT.md). No future uptime has been verified.
