# Phase 8 release record

Public deployment is pending owner access. No verified public URLs, deployed browser screenshots, production ordering results or cold/warm benchmarks exist. The owner subsequently created the private GitHub repository. No paid plan or deployment was provisioned. See [release instructions](DEPLOYMENT.md).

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
