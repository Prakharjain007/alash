# ADR 0004 — Opaque session cookies + CSRF double-submit, same-origin via Next.js rewrites

**Status:** Accepted (2026-11-09)

## Context
Studio staff sign in with Google, phone OTP or email + password. Sessions must be revocable (staff removed, password changed), and no token may be readable by page JavaScript.

## Alternatives
1. JWT access + refresh tokens in localStorage. Readable by any XSS; hard to revoke.
2. JWT in HttpOnly cookies. Still hard to revoke before expiry, and still needs CSRF protection.
3. **An opaque random session token in an HttpOnly cookie, stored hashed in PostgreSQL.** Chosen.

## Decision
- Login creates a 256-bit random token. Only its SHA-256 hash is stored in `sessions`. The cookie is `sid` with `HttpOnly; Secure; SameSite=Lax; Path=/`.
- Sessions last at most 30 days and expire after 7 idle days. Use refreshes `last_seen_at` at most once per hour. Logout, password change and removal from a studio revoke sessions.
- A new session is issued on every login, so a fixed session ID can't be reused (session fixation).
- **CSRF:** a double-submit cookie `csrf_token` (readable, `SameSite=Lax`) must be echoed in the `X-CSRF-Token` header on every unsafe method. The backend compares the two in constant time.
- The browser calls the API **same-origin**: Next.js rewrites `/api/*` to the FastAPI service. Server components call the backend directly and forward the user's cookies.
- Passwords are hashed with Argon2id (argon2-cffi defaults). Reset and email-verification tokens are single-use, stored hashed, and expire in 30 minutes. Phone OTPs are 6 digits, stored hashed, expire in 10 minutes, and allow 5 attempts.
- Login, OTP and reset endpoints are rate limited and give the same response whether or not the account exists (docs/SECURITY.md).

## Why
Instant revocation, no secret exposed to JavaScript, and no browser CORS.

## Trade-offs
One database read per authenticated request: a primary-key lookup on the hashed token. It can be cached later if it shows up in profiles.

## Revisit when
Native mobile apps arrive. They will get bearer tokens issued through the same `sessions` table.
