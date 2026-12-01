# API design

REST over JSON at `/api/v1`. The OpenAPI spec is the contract (ADR 0010): `backend/openapi.json`, browsable at `http://localhost:8000/docs` outside production.

## Conventions

- **Resources** are plural nouns (`/bookings`, `/crew`). Sub-resources nest one level (`/bookings/{id}/functions/{fid}`).
- **Methods:** `GET` reads, `POST` creates, `PATCH` partially updates, `PUT` replaces a whole collection (`/contacts`), `DELETE` removes.
- **Status codes:** 200 ok, 201 created, 202 accepted (message sent), 204 no content, 401 not signed in, 403 not allowed, 404 not found or not yours, 409 conflict, 413 too large, 422 invalid, 429 rate limited, 503 dependency down.
- **Tenant scope** comes from the session's active studio, never from the URL or body.
- **Pagination:** `?limit=25&offset=0` (limit ≤ 100). Responses are `{items, total, limit, offset}`.
- **Filtering:** plain query params (`?q=`, `?status=`, `?date_from=`).
- **IDs** are UUIDs. **Money** is integer `*_paise`. **Dates** are `YYYY-MM-DD`, times `HH:MM:SS`.
- **Request IDs:** every response has `X-Request-ID`; errors repeat it in the body.

## Error format

```json
{
  "error": {
    "code": "booking_clash",
    "message": "This booking clashes with other bookings. Review the clashes and confirm to continue.",
    "details": { "clashes": [ { "type": "crew", "event_date": "2026-12-12", "crew_member_name": "Aman" } ] },
    "request_id": "9c05de82…"
  }
}
```

`validation_error` details are `[{field, message, type}]` with dotted field paths (`functions.0.event_date`).

| Code | Status | Meaning |
| --- | --- | --- |
| `unauthenticated` | 401 | No valid session |
| `csrf_failed` | 403 | Missing or wrong `X-CSRF-Token` |
| `bad_origin` | 403 | Untrusted `Origin` on a write |
| `studio_required` | 403 | No active studio, or membership removed |
| `forbidden` | 403 | Role lacks the capability |
| `owner_protected` | 403 | Tried to change or remove the owner |
| `not_found` | 404 | Missing, or belongs to another studio |
| `email_taken` / `already_member` | 409 | Duplicate |
| `booking_clash` | 409 | Date, crew or staff clash; resend with `acknowledge_clashes: true` |
| `last_function` / `client_has_bookings` / `crew_in_use` | 409 | Delete would break integrity |
| `invalid_token` / `invalid_otp` / `invalid_credentials` | 422 / 401 | Auth flows |
| `rate_limited` | 429 | Wait `Retry-After` seconds |

## Endpoints (S1)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| POST | `/auth/register` | Anyone | Email + password; signs in; sends verification email |
| POST | `/auth/login` | Anyone | Same error for unknown email and wrong password |
| POST | `/auth/logout` | Signed in | Revokes the session |
| GET/PATCH | `/auth/me` | Signed in | User, active studio, role, capabilities |
| PUT | `/auth/active-studio` | Signed in | Switch studio (must be a member) |
| POST | `/auth/otp/request`, `/auth/otp/verify` | Anyone | Phone sign-in or sign-up |
| POST | `/auth/password-reset/request`, `/confirm` | Anyone | Always 202 on request |
| POST | `/auth/email/verify`, `/auth/email/resend` | Anyone / signed in | |
| GET | `/auth/google/start`, `/auth/google/callback` | Anyone | Redirect flow, PKCE + state + nonce |
| POST | `/studios` | Signed in | Creates studio; caller becomes owner |
| GET | `/studios/mine` | Signed in | Studios the user belongs to |
| GET/PATCH | `/studios/current` | Member / studio.manage | Profile and branding |
| POST/PUT | `/studios/current/logo/upload`, `/studios/current/logo` | studio.manage | Signed upload, then confirm |
| POST | `/studios/current/onboarding/complete` | studio.manage | |
| GET | `/team/members` | Member | |
| PATCH/DELETE | `/team/members/{id}` | team.manage | Never the owner or yourself |
| GET/POST/DELETE | `/team/invitations[/{id}]` | team.manage | 7-day email link |
| GET/POST | `/invitations/{token}[/accept]` | Anyone / signed in | |
| GET/POST/GET/PATCH/DELETE | `/clients[/{id}]` | clients.read / clients.write | Search `q`, paginated |
| GET/POST/PATCH/DELETE | `/crew[/{id}]` | crew.read / crew.write | Rates only with finance.read |
| GET/POST | `/bookings` | bookings.read_* / bookings.write | List is filtered for assigned-only roles |
| POST | `/bookings/availability` | bookings.write | Clash preview |
| GET/PATCH | `/bookings/{id}` | read / write | `status` cancels or completes |
| PUT | `/bookings/{id}/contacts` | bookings.write | Replace, max 2 |
| POST/PATCH/DELETE | `/bookings/{id}/functions[/{fid}]` | bookings.write | Clash rules apply |
| GET | `/calendar?start&end` | bookings.read_* | Range ≤ 92 days |
| GET | `/health`, `/health/ready` | Load balancer | Not under `/api/v1` |

## Endpoints (S2–S6)

The full list is `backend/openapi.json`. Groups, all under `/api/v1`:

| Group | Paths | Auth |
| --- | --- | --- |
| Billing | `/billing/*` (letterheads, invoices, payments, receipts, expenses, quotations, order PDF, lock and unlock) | Session + `finance.read` or `billing.manage`, plus the billing unlock |
| Share | `/share/{token}` and quotation `/info`, `/comments` and `/accept` under the token | Public signed token, rate limited |
| Media | `/media/*` (folders, multipart upload tickets, resume, complete, abort, Drive connect and import) | Session + `media.upload` or `media.manage` |
| Gallery (studio) | `/galleries/orders/{id}*` (settings, selectors, people, QR, Drive export) | Session + `media.manage` |
| Gallery (client) | `/g/{code}*` (access, photos, picks, submit, downloads, ZIP, people, enquire) | Gallery cookie `g_<code>` from PIN or album ID + date |
| Images | `/img/{token}` | Signed expiring token (ADR 0013) |
| Guest | `/guest/{guest_code}*` (OTP, Google, consent, match, confirm, photos, WhatsApp, forget, enquire) | Guest cookie after WhatsApp OTP or Google |
| Studio QR | `/studio-qr`, `/studio-qr/qr.svg`, `/s/{code}?q=...` | Session for studio QR settings and artwork. Public event lookup is rate limited. |
| CRM and growth | `/tasks`, `/leads`, `/analytics/orders/{id}`, `/exports/*.xlsx`, `/g/{code}/enquire`, `/guest/{guest_code}/enquire` | Session for staff routes. Public enquiry routes are rate limited. |
| Notifications | `/notifications*` | Session |
| Subscription | `/subscription*`, `/webhooks/razorpay` | Session + `studio.manage`; webhook verified by signature |
| Admin | `/admin/*` | `users.is_superadmin` |
| Privacy | `/privacy/export`, `/privacy/delete-studio`, `/privacy/delete-account` | Session (owner for studio actions) |

## Changing the contract

1. Change the Pydantic schemas or routes.
2. `cd backend && uv run python scripts/export_openapi.py`
3. `cd frontend && npm run api:generate && npm run typecheck`

The contract test fails until step 2 is done. A breaking change needs `/api/v2`.
