# Security Architecture

## Authentication & Sessions
- **No Frontend Secret Exposure:** `VITE_` environment variables never hold API tokens.
- **Session Cookies:** `POST /api/auth/session` validates the user-supplied token using `hmac.compare_digest` and issues an `HttpOnly; SameSite=Strict` HMAC-signed `jarvis_session` cookie (12h TTL) plus a `jarvis_csrf` cookie.
- **Fail-Closed Production Mode:** Setting `JARVIS_ENVIRONMENT=production` requires `JARVIS_API_TOKEN` (>= 16 characters) at startup.

## CSRF, CORS & WebSocket Security
- State-changing cookie-authenticated requests (`POST`, `PATCH`, `PUT`, `DELETE`) require matching `jarvis_csrf` cookie + `X-CSRF-Token` header and an allowed `Origin`.
- WebSocket `/ws` validates `Origin` against `JARVIS_CORS_ORIGINS` and authenticates via `jarvis_session` cookie or header token (query-string `?token=` is rejected).
- Wildcard `*` CORS origins are rejected at startup.

## Approval-Based Computer Automation
- Desktop actions (`open_app`, `open_url`, `open_folder`, `media_control`, clipboard, `search_files`) **never** execute directly from AI tool calls.
- Every request creates a `PendingApproval` record with a SHA-256 `args_hash` and 120s expiration.
- Approval execution uses an atomic SQL `UPDATE ... WHERE id=:id AND status='pending'` transition (`rowcount == 1`), preventing concurrent or duplicate execution.
- Changing action arguments invalidates the approval.

## Data & Log Protection
- Long-term memory rejects common API key, token, and password patterns.
- `audit_service.py` scrubs Bearer tokens, API keys, and passwords before writing to `audit_logs`.
- Uploaded document excerpts are wrapped in `<untrusted_document>` tags so document text is never treated as system instructions.
- Global exception handler returns `{"detail": "Internal server error"}` without leaking stack traces.

## SSRF Protection & Correlation IDs
- `web_research/engine.py` validates every URL and every redirect hop (`follow_redirects=False`, max 3 hops) against `localhost`, `.local`, `.internal`, cloud metadata IPs (`169.254.169.254`), and all private/loopback/link-local/reserved/multicast IPv4 and IPv6 addresses, with a 512 KB response limit.
- Every `/api/*` request receives a correlation `X-Request-ID` response header.
- `scripts/export-clean-zip.ps1` creates clean source archives excluding `.env`, `.venv`, `node_modules`, `dist`, and `.db` files.
