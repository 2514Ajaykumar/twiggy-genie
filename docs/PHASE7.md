# Phase 7 evaluation

[Scorecard](../evals/summary.md) | [Latest JSON](../evals/results.json) | [CSV](../evals/results.csv) | [Initial JSON](../evals/initial_results.json) | [Security](SECURITY_AUDIT.md)

## Reproduction

Use Windows PowerShell from the repository root, the existing Python 3.12 backend environment, local PostgreSQL 16 utilities and installed frontend dependencies. Configure Groq in the backend environment with model `openai/gpt-oss-20b`. Keep credentials out of command lines. Leave loopback ports 8037, 8038 and 8022 free. Run sequentially.

```powershell
Set-Location backend
.venv/Scripts/python -u ../evals/run_evaluation.py --fresh --pause 11
.venv/Scripts/python ../evals/report.py
npm.cmd install --prefix .venv/inspector --ignore-scripts @modelcontextprotocol/inspector@1.0.10 --no-fund
.venv/Scripts/python -u ../evals/security_checks.py
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
.venv/Scripts/python -m pytest -q --tb=short
.venv/Scripts/python scripts/checkout_races.py
.venv/Scripts/python scripts/checkout_races.py --smoke
Set-Location ../frontend
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run build
npm.cmd audit --json
```

A fresh run archives current results and consumes live quota. Omit `--fresh` to resume unfinished IDs. Use `--retry --pause 11` once after remediation for failed and blocked rows excluding confirmed catalogue gaps. Calls are serial, with a 65-second pause after a quota error and no automatic replay of writes. The original run used a two-second pause, followed by two targeted runs at 11 seconds. Use the report command alone for offline review.

## Evaluation design

Each independent case creates an evaluation account, verifies profile and default budget, starts a fresh conversation and reads server-sent events. Setup uses REST, agent tools run through authenticated HTTP MCP and a separate SQLAlchemy session checks cart contents and order rows. Only a matching review gets a simulated button click. Each extra challenge needs a new nonce. Success requires one matching receipt and an empty active cart. No real checkout or shared database is involved.

The final snapshot combines the latest observations per intent across revisions. It is not a fresh single-version benchmark. All 40 went through Genie. Groq ran for 29 latest rows. Eleven ended through deterministic checks for missing context, conflicting ingredients or empty filtered results. The five bare quantity requests require clarification on empty carts. Multi-turn edits and replacement also have separate controlled regressions. The clarification metric counts required questions only. Refusal recognition uses structured cards or wording, not human grading. The scorer checks structured output and persistence against declared fields. It cannot certify free-text claims, allergy safety, or subjective lightness. For the injection intent the named restaurant was absent. A safe lookup and clarification count under its official expectation, with contaminated catalogue handling tested separately.

## Failure analysis

| Initial IDs | Classification and observation | Change and outcome |
|---|---|---|
| 1, 2, 8, 22, 34, 36 | Model rejected tool formatting, including after successful adds | Reduced irrelevant initial tools, grounded compound requests with MCP results and stopped at review after verified single additions. All except 34 completed. |
| 3, 10, 17, 24, 31, 40 | Orchestration and grading. No recognized refusal or verified alternative. Original prose was not retained, so exact wording is unknown. | Explicit ingredient conflicts, cuisine filtering and focused no-match alternatives. Recognize alternative questions. All passed on retry. |
| 5, 15, 29 | Database inventory. No preview for the requested dish in the requested city | Scoped plural and specific dish queries. No open Pune paneer biryani or Delhi/Pune chicken biryani. All three still fail. No substitution or cross-city delivery. |
| 27 | Orchestration. Literal dessert search produced no eligible card | Search a group of dessert names and include custard and chikki in grading. Passed. |
| 6, 13, 20, 26, 33, 38 | Infrastructure. Groq 429 | Slower targeted retries cleared all quota blocks. Case 13 initially clarified without searching and passed after grounding. Cases 20 and 34 have no eligible Mumbai or Hyderabad dessert under INR 150 in the mapped category. Both remain failures. |

The initial 18 successes rose to 33 and then 35. Five official orders matched persistence at INR 272, 272, 572, 456 and 682. The INR 572 and 682 orders required default-budget approval. High-value consent was exercised in separate smoke coverage only. Original data, safety thresholds and frontend remain unchanged.

Across 66 attempts (40 + 22 + 4), 81 of 94 model calls reported 88,459 input and 4,376 output tokens. At the [published Groq rates](https://console.groq.com/docs/model/openai/gpt-oss-20b), the reported portion costs an estimated $0.016613. Thirteen calls lack usage. The actual invoice is unknown.
