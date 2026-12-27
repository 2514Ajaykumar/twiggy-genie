# Proposed API Contract

## REST

### Health

`GET /health`

Response `200`:
```json
{"status":"ok"}
```

### Authentication (Phase 1)

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `GET /api/profile`
- `PATCH /api/profile`

### Evaluation

`POST /api/eval/token`

Request:
```json
{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
```

Response:
```json
{"token":"..."}
```

Every successful request creates a fresh isolated user.

## Phase 2 Commerce

Authenticated endpoints:

- `GET /api/restaurants`
- `GET /api/restaurants/{restaurant_id}`
- `GET /api/restaurants/{restaurant_id}/menu`
- `GET /api/dishes/search`
- `GET /api/cart`
- `POST /api/cart/items`
- `PATCH /api/cart/items/{dish_id}`
- `DELETE /api/cart/items/{dish_id}`
- `DELETE /api/cart`
- `GET /api/orders`
- `GET /api/orders/{order_id}`
- `POST /api/orders/{order_id}/cancel`

Cart and dish totals are server-calculated. Checkout is intentionally absent until secure confirmation is implemented.

## Phase 3 Secure Checkout

- `POST /api/cart/preview`
- `POST /api/orders/place`
- `POST /api/orders/approve`

`place` accepts `confirmation_id` and optionally `approval_challenge_id`. Preview creates no order.

Above Rs.2000, first placement requires a separate approval challenge. External MCP clients must present the structured preview, obtain user approval, call approval, then place with the challenge.

## MCP

Endpoint: `POST /mcp`  
Authentication: `Authorization: Bearer <JWT>`

Required tools:

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search and filter restaurants |
| `get_menu` | Read a restaurant menu |
| `add_to_cart` | Add or update a cart item |
| `view_cart` | Read the authenticated user's cart |
| `preview_order` | Return total and secure confirmation ID |
| `place_order` | Atomically place an order |
| `track_order` | Read order status |
| `cancel_order` | Cancel when allowed |

All tool inputs and outputs use Pydantic-validated typed schemas. Tool data must never include unrestricted LLM instructions.

## Phase 4 MCP

- Transport: official MCP Python SDK Streamable HTTP
- Endpoint: `/mcp`
- Stateless HTTP mode
- Authentication: `Authorization: Bearer <JWT>`
- Required tools: the eight names listed above
- Additional tools: `update_cart_item`, `remove_from_cart`, `clear_cart`, `approve_order`

Business tool failures return JSON-RPC text content with `success: false` and a machine-readable `error.code`. MCP protocol/authentication failures use protocol/HTTP errors.


## Phase 5 authenticated chat

Use a bearer JWT on all paths under /api/chat/conversations. POST creates a conversation, GET lists up to 100, GET /{id} returns the latest 60 turns in chronological order and DELETE /{id} deletes an idle conversation. An unowned ID returns 404.

Send POST /{id}/messages with JSON containing message (1 to 1600 characters), turn_id (new UUID) and version (current integer, initially zero). POST /{id}/confirm uses nonce from the latest review event in place of message. Reused submissions, concurrent turns and stale versions return 409. Reload history before continuing. The per-user limit is 15 turns per minute. HTTP 429 indicates throttling.

Read text/event-stream via authenticated fetch. Each data line is JSON with type, conversation_id, turn_id and version. Comments are keepalives. Events can include message_start, constraints_updated, text_delta, tool_start, tool_result, recommendations, cart_updated, cart_change, clarification_required, confirmation_required, approval_required, order_placed, order_status, error and message_done. Check error events even after HTTP 200. The final event includes metrics with model, model_calls, tool_calls, tool_errors, constraint_violations, per-step usage, latency_ms and order_id. Usage is empty if unreported. Challenge responses count as rejected tool calls. Timings cover producer work before final persistence. Do not automatically replay an interrupted request.

MCP also exposes replace_cart_item, latest_order and checkout_status. The last tool requires a user-owned confirmation secret and is hidden from Gemini. The authenticated HTTP surface is the intended evaluation path.
