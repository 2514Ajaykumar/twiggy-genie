# Security and Guardrail Strategy

## Threat Model

- Cross-user cart, order, profile, or conversation access.
- Replay and concurrent duplicate checkout.
- Cart tampering, stale confirmation, and wrong-price checkout.
- Allergens or diet restrictions bypassed by tool arguments.
- Prompt injection embedded in restaurant or dish fields.
- JWT leakage, weak password storage, and public-endpoint abuse.
- Secret exposure in logs or client bundles.
- Database access exposed directly to the model.

## Mitigations

- JWT identity is verified by backend authentication and mapped to an isolated user.
- Object-level authorization is checked for every cart, order, and conversation operation.
- Argon2 password hashes and short-lived JWTs are used.
- All prices are server-calculated from dish records.
- Cart and order mutations use transactions.
- Confirmation IDs are cryptographically random, expiring, user-bound, cart-version-bound, total-bound, address-bound, and profile-bound.
- Confirmation consumption and order creation are atomic.
- A cart change invalidates prior confirmations.
- `preview_order` uses a binding fingerprint and `place_order` rejects mismatches.
- Hard allergen and diet checks execute in shared backend mutation and checkout services.
- Restaurant descriptions are treated as untrusted text and omitted from LLM context when unnecessary.
- Public evaluation-token and AI endpoints receive rate limiting.
- CORS is environment configured and secrets stay server-side.
- Logs are structured and exclude passwords, tokens, and sensitive payload fields.

## Declared-Allergen Limit

The system only validates allergens explicitly declared in the dataset. It must never represent this as a medical allergy guarantee.

## Phase 1 Authentication

- Passwords use Argon2.
- JWT identity comes only from a verified signature and subject.
- JWTs use explicit HS256 signing, issuer, audience, and expiry configuration.
- Production startup requires `JWT_SECRET`.
- Evaluation users receive fresh UUID identities and isolated profiles.
- Browser tokens are kept in `sessionStorage`; logout removes them. This avoids durable localStorage retention but does not eliminate XSS risk.

## Phase 3 Checkout

- Confirmation IDs are cryptographically random and stored as SHA-256 hashes.
- Preview and placement use a canonical checkout fingerprint plus cart and profile versions.
- Cart mutations and relevant profile changes invalidate active confirmations.
- Placement locks confirmation and cart rows and creates order, snapshots, status event, and cart/confirmation state atomically.
- Replay returns a consumed-confirmation result with the existing order reference, never a second order.
- Orders above Rs.2000 require a separate expiring approval challenge.
- Backend confirmation validity is distinct from human user consent. The protocol cannot independently prove a human approved an external MCP call.

## Phase 4 Remote MCP

- The MCP transport uses stateless Streamable HTTP at `/mcp`.
- Every MCP operation verifies a bearer JWT and derives the active user at the transport boundary.
- MCP tool calls use request-scoped database sessions and never accept user IDs.
- Catalogue descriptions are not returned as instructions; MCP results contain allowlisted structured fields.
- Tool calls reuse commerce, safety, cart and checkout services rather than direct order bypasses.
- MCP session state is not used for identity, and no global mutable current-user variable is used.


## Phase 5 controls and operating limits

Use a strong stable JWT_SECRET. Fernet protects pending checkout material with a domain-separated key derived from the signing secret, owner and conversation. Rotation invalidates pending approvals. Confirmation secrets and delivery addresses are removed before preview events. Only safe argument fields and result counts, totals, versions, status and error codes enter traces. User text is stored and sent to the provider. Pattern-based token redaction cannot recognize every secret. Do not submit credentials in chat.

The model cannot call approve_order, place_order or checkout_status. Only an exact affirmative message on a pending version or a current button nonce can advance checkout. A change request discards review. Profile restrictions apply independently of model arguments. Structured catalogue strings are untrusted and React renders text. Allergen checks apply only to declared dataset allergens. Extraction is conservative for recognized patterns and incomplete for arbitrary language. Confirm dietary requirements in the preview.

Configure MCP_BASE_URL only on the server. Use trusted private routing or HTTPS, restrict outbound access and avoid redirects to other hosts. Serve the frontend and API on the same origin or configure exact CORS origins. Disable proxy buffering for chat, preserve Authorization, set read timeouts above 210 seconds, and avoid logging bodies, authorization headers and query credentials. Apply ingress limits to registration, evaluation tokens and chat. Verify proxy behavior, key rotation, quotas, concurrent checkout and abuse controls before deployment.
