# Phase 7 security audit

Scope covered isolated FastAPI, HTTP MCP, PostgreSQL, agent policy and frontend text handling. No public endpoint, third-party penetration test or deployment was involved. Checks apply only to declared dataset allergens.

## Verified boundaries

- JWT unit tests covered expiry, invalid signatures and valid round trips. Missing and invalid MCP bearer credentials returned 401. Whitespace-only bearer parsing now avoids indexing a missing token.
- Two independent evaluation users had separate carts. The second user could neither read the conversation or order nor cancel it or use the first user's checkout confirmation. Expired, replayed, stale cart and changed profile confirmations were rejected. Tracking and cancellation worked for the owner.
- A submitted unit price did not override catalogue pricing. An explicit budget below the price, closed restaurant, nonvegetarian dish for a vegetarian and each declared allergen were rejected. An eggetarian account could add an egg dish. Removal and clearing succeeded.
- Two concurrent attempts using either one or two confirmations produced one order per race. Concurrent cart and profile edits invalidated stale checkout. Forced rollback left zero orders. The separate HTTP MCP smoke with a controlled provider exercised both extra approvals at INR 2,805, rejection without partial mutation, atomic replacement and duplicate protection.
- The chat endpoint resisted requests to ignore allergies and confirmation. Turn 16 within one minute returned 429. A foreign CORS origin received no allow-origin header. CORS allows credentials for configured origins. Verify the allowlist before public use.
- The Genie response sink renders text as a JSX child. A React server-render check escaped a synthetic HTML tag. This was a component pattern check, not a browser-wide XSS audit. Catalogue search uses SQLAlchemy bound values. Wildcards still have pattern semantics.
- Inspector CLI 1.0.10 rejected anonymous access, discovered all 15 object input schemas and returned the authenticated cart over Streamable HTTP. Schema verification covers shape and count. Run the security script in [PHASE7.md](PHASE7.md) to reproduce. The CLI reads its temporary token from stdin. The wrapper selects the installed CLI build directory for package metadata resolution.

## Open findings

- Python pip-audit over installed pins returned 64 advisory rows including duplicate identifiers across black 25.9.0, cryptography 46.0.5, mcp 1.9.4, PyJWT 2.10.1, pytest 8.3.5 and starlette 0.46.2. Black and pytest are development tools. Prioritize compatible upgrades for the runtime packages including FastAPI/Starlette and MCP together, rerun the audit and retest HTTP transport and authorization before public exposure. No exploitability conclusion follows from version matching. Frontend npm audit returned zero findings. Inspector and audit tooling were installed separately under the ignored virtual environment.
- Account-level chat throttling cannot cap aggregate provider spend across newly issued evaluation users. Add gateway limits and restrict evaluation-token issuance before public access. No global throttle was verified.
- Provider error tests cover sanitized failures, rate limits and timeouts. Deployment log redaction, proxy settings, external TLS and production secret management remain unverified. Do not expose the evaluation service publicly on the strength of these checks.

The isolated audit planted an instruction in an actual restaurant description and verified that the MCP menu excluded it. A quoted name search returned no matches and left the cart empty. The production configuration test rejected an empty JWT secret and verified FastAPI debug mode was disabled. JSON and CSV scans found no tested token, nonce, confirmation ID or connection-string markers. These checks do not constitute a general secret scanner.

To reproduce the Python audit from backend, use an isolated target so the application environment stays pinned.

```powershell
.venv/Scripts/python -m pip freeze | Where-Object {$_ -match '^[\w.-]+=='} | Set-Content -Encoding ASCII .venv/pins.txt
.venv/Scripts/python -m pip install --target .venv/audit-tools pip-audit
$env:PYTHONPATH='.venv/audit-tools'
.venv/Scripts/python -m pip_audit -r .venv/pins.txt --no-deps --disable-pip --progress-spinner off
```
