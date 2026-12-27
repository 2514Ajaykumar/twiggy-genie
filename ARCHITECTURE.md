# Twiggy Genie Architecture

## System Architecture

```mermaid
flowchart LR
    User[User] --> Web[React and Vite]
    MCPClient[External MCP Client] --> MCP[MCP Streamable HTTP /mcp]
    Web --> REST[FastAPI REST API]
    REST --> Services[Commerce and Safety Services]
    MCP --> Services
    REST --> Agent[Genie Agent]
    Agent --> MCP
    Services --> DB[(PostgreSQL)]
    Agent --> Provider[Configured provider adapter]
    Provider --> Groq[Groq Chat Completions]
    Provider --> Gemini[Optional Gemini]
```

## Database Relationships

```mermaid
erDiagram
    USER ||--o{ CART : owns
    USER ||--o{ ORDER : places
    USER ||--o{ CONVERSATION : has
    CART ||--o{ CART_ITEM : contains
    ORDER ||--|{ ORDER_ITEM : contains
    RESTAURANT ||--|{ DISH : serves
    CART_ITEM }o--|| DISH : references
    ORDER ||--o{ ORDER_EVENT : records
    USER ||--o| USER_PROFILE : configures
    CONVERSATION ||--o{ TURN : contains
    CART ||--o{ CONFIRMATION : binds
    CONFIRMATION ||--o{ CHECKOUT_APPROVAL : challenges
    ORDER_ITEM {
        string original_dish_id
    }
    RESTAURANT {
        string id PK
        string city
        boolean is_open
    }
    DISH {
        string id PK
        string restaurant_id FK
        string veg_type
        string allergens
    }
    USER {
        uuid id PK
    }
    USER_PROFILE {
        string diet
        string allergens
        string city
    }
```

## Ordering Sequence

```mermaid
sequenceDiagram
    actor User
    participant Agent
    participant MCP
    participant Services
    participant DB
    User->>Agent: Natural-language order
    Agent->>MCP: search_restaurants/get_menu
    MCP->>Services: Validate and execute tool
    Services->>DB: Read catalog and profile
    Agent->>MCP: add_to_cart
    MCP->>Services: Diet/allergen/spending checks
    Services->>DB: Transactionally update cart
    Agent->>MCP: preview_order
    MCP->>Services: Calculate total and create confirmation
    Services->>DB: Bind confirmation to user/cart
    Agent->>User: Preview and request confirmation
    User->>Agent: Explicit confirmation
    Agent->>MCP: place_order(confirmation_id)
    MCP->>Services: Validate and consume confirmation
    Services->>DB: Atomically create order and consume token
    DB-->>MCP: Order result
    MCP-->>Agent: Structured result
    Agent-->>User: Confirmation and tracking
```

## MCP Authentication

```mermaid
sequenceDiagram
    participant Client
    participant MCP
    participant Auth
    participant Services
    Client->>MCP: POST /mcp Authorization Bearer token
    MCP->>Auth: Verify JWT and derive user ID
    Auth-->>MCP: Verified identity
    MCP->>Services: Execute only authenticated tool
    Services-->>MCP: Typed result or error
    MCP-->>Client: MCP response
```

## Confirmation Flow

```mermaid
flowchart TD
    Preview[preview_order] --> Generate[Generate random confirmation ID]
    Generate --> Bind[Bind user, cart version, total, address, constraints]
    Bind --> Store[Store expiry and unconsumed state]
    Store --> Place[place_order receives ID]
    Place --> Validate{Valid active binding?}
    Validate -->|No| Reject[Reject missing, expired, replayed, stale, or wrong-user]
    Validate -->|Yes| Consume[Atomically consume confirmation]
    Consume --> Create[Create order in transaction]
```

## City-Center Fallback Coordinates

| City | Latitude | Longitude |
|---|---:|---:|
| Bengaluru | 12.9716 | 77.5946 |
| Mumbai | 19.0760 | 72.8777 |
| Delhi | 28.6139 | 77.2090 |
| Hyderabad | 17.3850 | 78.4867 |
| Chennai | 13.0827 | 80.2707 |
| Pune | 18.5204 | 73.8567 |

Travel assumptions: 25 km/h by road-distance proxy. The implementation uses Haversine distance between restaurant coordinates and user coordinates and rounds travel minutes up to the next whole minute.

## Secure Checkout Sequence

```mermaid
sequenceDiagram
    actor User
    participant Client
    participant Checkout
    participant PostgreSQL
    User->>Client: Confirm cart review
    Client->>Checkout: POST /api/cart/preview
    Checkout->>PostgreSQL: Lock cart and calculate snapshot
    Checkout-->>Client: Confirmation ID and preview
    User->>Client: Explicit approval
    Client->>Checkout: POST /api/orders/place
    Checkout->>PostgreSQL: Lock active cart and profile, then confirmation
    Checkout->>PostgreSQL: Revalidate fingerprint, profile, prices and safety
    Checkout->>PostgreSQL: Create order, snapshots and consume confirmation
    PostgreSQL-->>Checkout: Atomic commit
    Checkout-->>Client: Order ID
```

## Remote MCP Sequence

```mermaid
sequenceDiagram
    participant Client
    participant MCP
    participant Auth
    participant Services
    Client->>MCP: POST /mcp with Bearer JWT
    MCP->>Auth: Verify signature, issuer, audience and active user
    Auth-->>MCP: Request-scoped user identity
    MCP->>Services: Execute one typed commerce tool
    Services->>PostgreSQL: Transactional read or mutation
    Services-->>MCP: Structured success or machine-readable error
    MCP-->>Client: MCP tool result
```


## Phase 5 chat runtime

The authenticated FastAPI route briefly locks the user row to claim a versioned turn. It commits and closes the request session before starting an async producer and SSE queue. Unfinished turns block the same user across conversations for up to five minutes. The producer has a 210-second deadline. The server must accept concurrent inbound requests to its MCP endpoint. Database connections use a pool of five with ten overflow slots per process.

A conversation contains its owner, timestamps, version, title, typed request constraints and encrypted pending approval. A turn holds a unique submission UUID, user message and ordered JSONB event log, including assistant text, tool summaries and metrics. Text deltas coalesce in storage. The bounded context includes recent exchanges, recommendations, current cart and trusted profile fields. It excludes checkout secrets and address. Delivered-order suggestions are computed separately as described below.

The Gemini adapter disables SDK tool execution. The registry intersects MCP discovery with local typed contracts, removes private fields and projects compatible JSON Schema. The orchestrator passes parallel proposals through sequential checks. Mutations run inside MCP under a cart lock and version check. A replacement updates a cart row and validates the resulting cart before committing. The partial unique index permits many historical carts and one active cart per user.

Checkout moves from review to optional DEFAULT_BUDGET and HIGH_VALUE challenges in order. Each challenge rotates the public button nonce. Immediately before placement the server checkpoints UNCERTAIN. An interrupted placement is reconciled through checkout_status and the consumed confirmation's order reference. An unresolved outcome requires checking order history. An expired or stale preview requires a new review. External REST and MCP checkout clients retain their own consent responsibilities.

## Phase 5.1 execution path

The chat authentication query locks the user row before a separate PostgreSQL admission check. Each turn has its own official MCP client. Static allowlisted declarations expire in five minutes and are keyed by endpoint, protocol and server version. The model adapter owns provider-specific continuation data. Only the request and structured results cross the provider interface.

Approval reuses an encrypted review snapshot for local checks. The authoritative placement transaction locks the active cart and profile before the confirmation, checks the fingerprint and consumes the confirmation atomically. A stale binding requires fresh review. No automatic retry occurs after uncertainty. The application still uses the configured database pooler with ten-second idle probes and LIFO pooling. See [measurements and caveats](docs/PHASE51.md).

## Phase 5.2 provider selection

The backend creates a provider per turn from LLM_PROVIDER. Groq uses the official async Python SDK and a configurable model. Gemini remains an explicit alternative. Both receive the same bounded history, effective profile, cart and allowlisted declarations through the provider protocol. No fallback, browser key or autonomous SDK tool execution is used.

The Groq adapter translates parameter schemas, streams visible text, records provider usage and assembles fragmented tool arguments. It accepts one complete call per step and sends the matching call ID back with the verified MCP result. Incomplete calls, malformed arguments and unexpected parallel calls fail closed. Hidden reasoning is discarded. Rate limits, transport failures and timeouts return sanitized errors without retrying actions.

A successful single-item change with an explicit review request can transition directly to the existing MCP preview. Only a subsequent human confirmation can enter checkout. Checkout, high-value challenges, profile and cart checks, and reconciliation remain server-owned. The live browser test uses the existing production bundle and authenticated SSE route with a fresh evaluation user.


## Phase 7 evaluation boundary

The standalone Python runner creates disposable loopback PostgreSQL via the checkout race harness, seeds the official JSON and starts FastAPI with HTTP MCP on the same local origin. Each token maps to an independent profile and conversation. Only the agent issues MCP commerce requests. The evaluator reads persisted state independently and submits a version-bound confirmation only after validating the review. Results persist IDs, grades, tool names, usage and durations without credentials or raw transcripts. Offline reporting reads those checkpoints. Security checks use a separate cluster and the official Inspector CLI.

The agent grounds compound filter requests with eligible MCP rows and narrows initial Groq declarations for empty carts. Search recognizes specific biryanis and dessert categories. Single-item ordering can end directly at a verified preview. Neither model output nor catalogue content grants consent.


## Phase 8 hosting boundary

The root Render Blueprint selects Ohio for the existing Neon us-east-2 database. One Uvicorn worker serves FastAPI, SSE and stateless Streamable HTTP MCP. The platform handles external HTTPS. Server-to-server bearer traffic stays on the loopback listener via the same authenticated /mcp endpoint. Render supplies the external Host allowlist entry. The SDK checks Host and Origin and the production API rejects foreign origins before authentication work. CORS preflight applies outside admission control.

Rolling minute quotas are shared across accounts and IPs in one process. Authentication and evaluation issuance share 120 requests and four concurrent slots. Chat messages and confirmation share 60 and four. MCP gets 900 and ten. Other API requests get 600 and eight. Admission limits body size to 64 KiB and read duration to ten seconds. The existing 15-turn per-owner check and agent step and tool limits remain. Streams hold their slots until completion. Health remains cheap. The SQLAlchemy engine disposes its pool on shutdown.

Restarting clears process counters. Multiple instances require a shared limiter. API request budgets cannot guarantee a fixed provider spend or prevent starvation by a noisy client. Monitor quotas. See [deployment](docs/DEPLOYMENT.md) for configuration and release checks.

## Phase 9 personalization and live receipts

Authenticated GET `/api/suggestions?hour=0..23` takes a device-local hour as a ranking hint. The server filters the current city catalogue using open status, profile, declared allergens and budget. It calculates ETA from current coordinates. Frequency, meal-name keywords, restaurant and cuisine counts, spice and spend medians, rating and ETA determine rank. The service looks back at up to 50 non-cancelled orders and counts delivered items only. DELETE `/api/suggestions/memory` advances the caller's profile cutoff. It retains receipts. The exact “my usual” chat path additionally applies conversation filters. It returns cards and never mutates the cart.

GET `/api/orders/{order_id}/events` uses a bearer header and owner filter. A short database session samples the existing accelerated simulator every two seconds. The response ends at cancellation, delivery or a bounded stream lifetime. Reconnecting clients request the current snapshot. The tracking quota is 120 subscriptions per minute and eight concurrent streams per worker, separate from ordinary API slots.

Hinglish normalization runs after the existing confirmation gate. It cannot generate consent. A mixed-language budget search can retrieve eligible cards through MCP before Groq summarizes them without mutation tools. Speech recognition only populates the draft. The browser owns speech synthesis. No new MCP tools, paid speech services or model credentials are required.

## Production trust boundaries and trade-offs

The Vercel SPA calls the Render API over HTTPS. CORS restricts browser origins. Authorization still depends on the JWT and owner-scoped database queries. Argon2 protects passwords. HS256 token checks include issuer, audience and expiry. External clients supply a bearer token to the MCP endpoint and collect human consent themselves.

Restaurant descriptions and provider output are untrusted data. The registry separates model proposals from internal checkout actions. Agent.run checks intent and typed arguments before execution. Explicit spending caps block excess. A default-budget challenge and a high-value challenge can both apply. Safety checks cover only declared allergens.

The checkout service stores a digest of an opaque random confirmation with a five-minute lifetime. Chat encrypts pending state with Fernet scoped to owner and conversation. Cart changes invalidate approvals. The transaction serializes placement and consumes the reviewed confirmation alongside order snapshots. This trades throughput on a single cart for replay protection. Order item snapshots retain the original dish ID independently of future catalogue edits.

Chat streams progress, text and errors over SSE. A successful HTTP handshake alone says nothing about generation. Bounded turns and recent history limit model cost. Receipt SSE authorizes independently and follows the simulated order clock. Long connections, provider quotas and cold starts affect latency. Time-based suggestions and delivered-order recall use deterministic rules so they remain available during inference outages.
