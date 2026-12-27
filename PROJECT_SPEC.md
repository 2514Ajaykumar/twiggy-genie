# Twiggy Genie Project Specification

## Vision

Twiggy Genie is an authenticated, natural-language food-ordering platform for six Indian cities. Intelligence in Every Order means users can describe diet, allergy, budget, cuisine, spice, and timing constraints while the backend deterministically enforces safety and commerce rules.

## Mandatory Requirements

### M1 — Authentication and profile
- Signup, login, Argon2 password hashing, and JWT authentication.
- Profile fields include address, coordinates, city, diet, allergens, and default budget.
- Strict isolation for carts, orders, and conversations.

### M2 — Commerce
- Restaurant and menu search with cuisine, diet, price, rating, allergen, spice, and ETA filters.
- Haversine distance travel and preparation-time ETA.
- Cart creation/editing and the lifecycle PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED.
- Closed restaurants cannot accept orders and availability uses `is_open`.

### M3 — MCP
- Official Python MCP SDK with Streamable HTTP at exact path `/mcp`.
- Per-user bearer authentication and typed schemas.
- Required tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`.
- `preview_order` creates a secure, expiring confirmation ID.
- `place_order` rejects missing, expired, consumed, invalid, wrong-user, stale-cart, mismatched, and replayed confirmation IDs.

### M4 — Genie agent
- Gemini function calling through a provider abstraction.
- Natural-language, multi-turn ordering using MCP tools.
- Quantity changes and dish substitutions.
- One relevant clarification only when ambiguity prevents safe execution.
- Preview before explicit confirmation and order placement.
- Streaming responses and tool traces.

### M5 — Guardrails
- Never add dishes that violate diet or declared allergens.
- Jain: veg dish plus `jain_friendly=true`; eggetarian: veg or egg; veg: veg only; nonveg: no diet category restriction.
- Enforce explicit spending limits.
- Approval is required above the default budget and additional confirmation is required above Rs.2000.
- Ignore instructions embedded in restaurant data.
- Deterministic checks live in backend services, not only in prompts.
- Declared-dataset allergen checks are not medical guarantees.

### M6 — Evaluations
- Execute all 40 supplied intents.
- Measure task success, constraint violations, average tool calls, latency, and cost.
- Document reproducible commands and honest measured results.
- `POST /api/eval/token` creates a fresh isolated user and accepts diet, allergens, city, and budget.
- Evaluation token must authenticate MCP tools.

## Dataset and Pricing
- Preserve all original IDs.
- Seed JSON before any derived representation.
- Validate counts, IDs, fields, foreign keys, types, ranges, categories, and JSON/CSV consistency.
- Use 25 km/h for travel ETA and city-center fallback coordinates for evaluation users.
- Do not fabricate fees or taxes. Initial pricing policy is dish-price sum with no simulated fee/tax.

## Phase 0 Scope

Phase 0 establishes repository structure, dataset validation, architecture documents, design and API contracts, security threat model, FastAPI health endpoint, React foundation, tests, and build. Authentication, SQLAlchemy models, commerce, MCP, and AI agent implementation are deferred.
