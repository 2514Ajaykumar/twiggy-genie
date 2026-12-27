# Phase 9 verification and walkthrough

## Using Genie

Start an empty conversation. The welcome screen shows up to three eligible dishes for the device's local hour. Select a dish to add it and request a review. The confirmation and extra approval steps remain separate. The time label describes a suggestion window, not live restaurant hours. The catalogue's open flag controls availability.

After a simulated delivery, ask “Show me my usual” to see eligible past dishes. Open the delivered-order summary on the welcome screen to see the most ordered venue and cuisine, median order total and median spice level. Clear memory excludes earlier purchases from future rankings. Order receipts and previous conversations remain available. A reset also excludes any in-flight order created before the reset.

Try “300 rupaye ke andar kuch spicy veg suggest karo”, “Peanuts nahi chahiye” and “Paneer ki jagah kuch kam spicy batao”. With exactly one item, “Isko do kar do” requests two portions. “Haan, order kar do” requests a fresh review. “Haan” alone cannot submit an order. These are supported mixed-language patterns. Full Hindi translation is outside this release.

Select English or Hindi, then Dictate. Check and edit the text before sending. Browser recognition may process audio remotely according to browser settings. Read aloud speaks the latest text answer on demand. Stop speaking interrupts playback. Voice support depends on the browser, installed voices, a secure context and microphone permission. Typing remains available.

## Local Chrome evidence

[Desktop suggestions](phase9/picks-1440.png) · [Mobile viewport](phase9/picks-390.png) · [Tracking during preparation](phase9/tracking.png)

The captures use a disposable PostgreSQL instance, the production frontend build and simulated orders. Mobile evidence is a Chrome viewport at 390 × 844. The desktop viewport is 1440 × 900. Controlled recognition and synthesis events test the interface without recording or playing audio. They cannot establish physical microphone accuracy or installed voice quality.

## Verification scope

On December 27 the local suite passed 135 tests with one warning. Five PostgreSQL concurrency and rollback checks, the security suite, Inspector and MCP smoke passed. TypeScript, Vite (1,578 modules) and npm audit (zero reported vulnerabilities) passed. The Chrome run verified owner isolation, cancellation, refresh during preparation, delivery, budget revalidation, “Show me my usual”, memory reset and controlled speech events.

After waiting for Groq quota, the local HTTP smoke ran seven mixed-language turns across two conversations. The first search used openai/gpt-oss-20b, one model call, two MCP calls and 961 reported tokens in 1,703 ms. The remaining six turns used deterministic checks. The cart reached INR 686 for two portions. Both Hindi approval phrases left zero orders. The smoke then cleared the test cart.

The database upgrade to aa5010000003 was verified on Neon. GitHub main received the implementation in 1e7fea8. The first external checks still showed the older API and frontend. Health and readiness alone do not verify these features.

The separate December 27 subset exercised 11 original cases. IDs 1, 3, 11 and 12 passed. ID 2 did not produce a checkout preview. IDs 4, 6, 7, 9, 10 and 13 were blocked by Groq rate limits. There were no recorded violations in those rows. Provider diagnostics reported zero of 100 daily requests remaining. This run does not replace the Phase 7 scorecard. No official data was edited.

Run from backend with the Python 3.12 environment active and PostgreSQL utilities on PATH. The browser test needs Chrome, Playwright and a built frontend. It runs Alembic on a fresh temporary database. The chat variant uses real Groq quota. Never point the smoke harness at production.

```powershell
python -m pytest -q --tb=short --disable-warnings
python scripts/checkout_races.py
python ../evals/security_checks.py
python scripts/checkout_races.py --smoke
python scripts/phase9_smoke.py --browser
python scripts/phase9_smoke.py --chat
```

## Release order

Verify the existing database is at aa5010000002 before applying the additive aa5010000003 migration. Run Alembic once before updating the backend. No seed is needed. The previous application can ignore the nullable column. Deploy the tested main commit to the existing Render service, then verify the Vercel production alias, an authenticated suggestion, a fresh chat and an owner-only event stream. On rollback, retain the column and restore compatible application builds. Never drop receipt history.

## Technical walkthrough

**Why derive preferences from receipts?** Delivered orders provide auditable evidence. A per-profile timestamp lets users reset the ranking without deleting transactions. The service considers up to 50 recent non-cancelled orders and uses only delivered ones. A dish counts once per matching receipt line. Cuisine and spice use current catalogue metadata.

**Can a usual dish bypass a new restriction?** The server filters by location, availability, profile diet, declared allergens and budget before ranking. In chat, current conversation constraints further restrict past dishes. Selection passes through the existing cart and checkout checks. Allergen checks depend on declared data only.

**How does the timeline survive refresh?** Reopening a receipt makes an authenticated fetch with the bearer header. The server checks ownership, reconciles the existing simulator and emits the current state. The client reconnects on interruption. A terminal update ends the stream. No frontend timer predicts progress.

**Can speech or the model confirm checkout?** Recognition edits the draft. Sending is a separate action. The existing explicit confirmation, approval and replay checks still run. The model has no placement tool. Ambiguous mixed-language responses never grant consent.

**What limits scale?** Each live subscription samples the database every two seconds using a short session. A separate concurrency limit protects ordinary API traffic. A larger deployment could publish committed status changes to subscribers. Group ordering was deferred to keep the checkout boundary unchanged.
