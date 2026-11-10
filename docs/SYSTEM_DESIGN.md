# System design

How requests, data and background work move through the system. Decisions are explained in [adr/](adr/README.md); this file describes the mechanics.

## Components

| Component | Code | Runs as | Scales by |
| --- | --- | --- | --- |
| Web app | `frontend/` (Next.js 16) | `next start` container | Instances behind the load balancer |
| API | `backend/app` (FastAPI) | `uvicorn app.main:app` container | Instances; stateless |
| Worker | `backend/app/jobs` (Procrastinate) | `procrastinate worker` container | Instances per queue |
| Database | PostgreSQL 16+ (RDS) | Managed | Instance size, then read replicas |
| Object storage | Cloudflare R2 | Managed | Unlimited |
| Image Worker | `edge/image-worker` (gallery slice) | Cloudflare Worker | Automatic |

## Request lifecycle (API)

1. **RequestContextMiddleware** assigns `X-Request-ID` (or accepts a well-formed inbound one) and binds it to every log line.
2. **SecurityHeadersMiddleware** adds `nosniff`, `DENY` framing, CSP, referrer and permissions policies, `no-store`, and HSTS in production.
3. **CORSMiddleware** allows only `CORS_ORIGINS`. Browsers normally never need it, because calls are same-origin through the Next.js rewrite.
4. **BodySizeLimitMiddleware** rejects bodies over 1 MB. Uploads go straight to storage, never through the API.
5. **OriginCheckMiddleware** rejects state-changing requests from untrusted `Origin`s.
6. Route dependencies resolve the session (cookie → hashed token → `sessions` row) and check CSRF on unsafe methods. Tenant routes then load the studio context (active studio → membership → role).
7. The service enforces capabilities and business rules, writes through SQLAlchemy and commits once. Audit rows join the same transaction.
8. Errors are converted to the single error format by the handlers in `app/core/errors.py`.

## Data flow: booking a wedding (TF4)

```mermaid
sequenceDiagram
  participant U as Owner (browser)
  participant W as Next.js
  participant A as API
  participant D as PostgreSQL
  U->>W: fills New booking form
  loop as dates/crew change (debounced 450 ms)
    U->>A: POST /bookings/availability
    A->>D: functions on those dates + their crew/staff
    A-->>U: clashes (date, crew, staff)
  end
  U->>A: POST /bookings {acknowledge_clashes:false}
  A->>D: validate client, crew, staff belong to studio
  A->>D: clash check again (server is the authority)
  alt clashes and not acknowledged
    A-->>U: 409 booking_clash + details
    U->>A: POST /bookings {acknowledge_clashes:true}
  end
  A->>D: one transaction: order, functions, crew links, staff links, contacts, audit row
  A-->>U: 201 OrderOut (+ warnings it accepted)
```

## Visibility rules

| Role | Bookings | Functions shown | Money | Client phone/email | Crew rates |
| --- | --- | --- | --- | --- | --- |
| Owner, manager | All | All | Yes | Yes | Yes |
| Photographer, editor | Only bookings with a function they're assigned to | Only assigned functions | No | No | No |

POC contacts are visible to everyone who can see the booking: the shoot team needs them on the day.

## Background jobs

| Task | Queue | Trigger | Idempotency |
| --- | --- | --- | --- |
| `maintenance.purge_expired_auth_data` | default | Daily 03:17 UTC | Deletes only expired rows; queueing lock prevents overlap |
| Web copies, face detection, Drive forwarding (S3) | media / ai | Upload complete | Per-photo queueing lock; state checked before acting |
| Selection reminders (S4) | notifications | Daily | One per selector per day |

Job arguments are stored in the database, so they never carry secrets. One-time codes and reset links are sent inside the request instead.

## Failure handling

| Failure | Behaviour |
| --- | --- |
| Database down | `/health/ready` returns 503, so the load balancer stops routing; requests fail with 500 `internal_error` |
| Email or SMS provider error | 503 `service_unavailable` with a retry message; nothing is half-committed (the send happens after commit) |
| Google token endpoint unreachable | 503; the sign-in page offers other methods |
| Duplicate submit of a booking | Each submit is a separate booking. The UI disables the button while saving |
| Concurrent edits of one booking | Row lock (`SELECT … FOR UPDATE`) on the order serialises writers |
