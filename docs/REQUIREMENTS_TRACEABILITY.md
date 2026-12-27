# Requirements Traceability Matrix

| ID | Requirement | Phase 0 Evidence | Later Verification |
|---|---|---|---|
| M1 | Authentication and profile | Signup/login/profile models and UI implemented | PostgreSQL integration and isolation tests |
| M2 | Commerce API | Deferred | Search, menu, cart, lifecycle, ETA tests |
| M3 | MCP server | Deferred | MCP Inspector and SDK contract tests |
| M4 | Genie agent | Deferred | Multi-turn evaluation runs and SSE tests |
| M5 | Deterministic guardrails | Architecture/contracts only | Service-level and agent end-to-end tests |
| M6 | 40 intents and metrics | Dataset and intents present | Reproducible eval command and report |
| D1 | Dataset validation | `scripts/validate_dataset.py`, `DATASET_REPORT.md` | Expanded JSON/CSV and range tests |
| SEC1 | Security architecture | `docs/SECURITY.md` | Penetration and replay tests |
| UI1 | Design foundation | React shell and design system | Full page and accessibility tests |
| DEP1 | Deployable foundation | FastAPI and Vite projects | Deployed URLs and smoke tests |
