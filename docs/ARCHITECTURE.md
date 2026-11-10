# Architecture

The system is a **modular monolith**:
- a FastAPI backend is the single source of truth for data, business rules and authorization;
- a Next.js frontend renders the studio app, the selection gallery and the guest app;
- a worker process runs background jobs from a PostgreSQL queue;
- Cloudflare R2 holds web copies, and each studio's Google Drive holds originals.

Decisions and their reasons are in [docs/adr](adr/README.md). Detailed designs: [SYSTEM_DESIGN](SYSTEM_DESIGN.md), [DATABASE_DESIGN](DATABASE_DESIGN.md), [API_DESIGN](API_DESIGN.md), [SECURITY](SECURITY.md), [STORAGE_DESIGN](STORAGE_DESIGN.md), [DEPLOYMENT](DEPLOYMENT.md), [TESTING_STRATEGY](TESTING_STRATEGY.md), [FEATURE_MAP](FEATURE_MAP.md).

## 1. High-level system

```mermaid
flowchart LR
  subgraph Users
    S[Studio owner / staff<br/>desktop browser]
    C[Couple + family<br/>phone browser]
    G[Guests<br/>phone browser]
  end
  subgraph Cloudflare
    CDN[CDN + WAF]
    IW[Image Worker<br/>signed URLs, watermark]
    R2[(R2<br/>staging + web copies)]
  end
  subgraph AWS Mumbai
    FE[Next.js frontend]
    API[FastAPI API<br/>/api/v1]
    W[Worker process<br/>Procrastinate queues]
    AI[AI worker<br/>ONNX CPU]
    DB[(PostgreSQL RDS<br/>+ pgvector + job queue)]
  end
  subgraph External
    GD[Google Drive<br/>studio originals]
    RZ[Razorpay]
    WA[WhatsApp Cloud API]
    MSG[MSG91 SMS]
    EM[Email provider]
  end
  S & C & G --> CDN --> FE
  FE -- "/api/* rewrite" --> API
  C & G -- images --> IW --> R2
  S -- presigned upload --> R2
  API --> DB
  W --> DB
  AI --> DB
  W --> R2
  W --> GD
  AI --> R2
  API --> RZ
  RZ -- webhooks --> API
  W --> WA & MSG & EM
```

## 2. Backend layering

Each feature lives in `backend/app/features/<name>/`:

| File | Responsibility |
| --- | --- |
| `router.py` | HTTP only: parse, call the service, serialize, status codes |
| `schemas.py` | Pydantic request/response models: the API contract |
| `service.py` | Business rules, permission checks, transactions, enqueuing jobs |
| `repository.py` | SQLAlchemy queries, always scoped by `studio_id` |
| `models.py` | Tables, constraints, indexes |
| `dependencies.py` | FastAPI dependencies specific to the feature |

Cross-cutting code lives in `app/core/` (config, errors, logging, middleware, security, permissions, rate limiting), `app/database/` (engine, base model, Alembic migrations), `app/integrations/` (email, SMS, WhatsApp, storage, payments, Google) and `app/jobs/` (queue facade and tasks).

```mermaid
flowchart TB
  R[router.py] --> SV[service.py]
  SV --> RP[repository.py]
  RP --> M[models.py]
  SV --> INT[integrations/*]
  SV --> Q[jobs/queue.py]
  SV --> P[core/permissions.py]
  R -.depends.-> D[dependencies: session, current user, studio context, CSRF]
```

## 3. Frontend–backend communication

```mermaid
sequenceDiagram
  participant B as Browser
  participant N as Next.js
  participant A as FastAPI
  participant D as PostgreSQL
  B->>N: GET /bookings (page)
  N->>A: GET /api/v1/auth/me (server component, cookies forwarded)
  A->>D: look up session by token hash
  A-->>N: user + active studio
  N-->>B: HTML shell + client components
  B->>N: POST /api/v1/bookings (same origin, sid + X-CSRF-Token)
  N->>A: rewrite to API
  A->>A: CSRF check, session, studio context, permission
  A->>D: transaction: insert order, functions, crew
  A-->>B: 201 booking JSON (typed by generated client)
```

## 4. Authentication and authorization

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as FastAPI
  participant D as DB
  participant P as Provider (Google / MSG91 / email)
  alt Email + password
    B->>A: POST /auth/login {email, password}
    A->>D: user by email; Argon2id verify
  else Phone OTP
    B->>A: POST /auth/otp/request {phone}
    A->>D: store hashed 6-digit code (10 min, 5 tries)
    A->>P: send SMS (job)
    B->>A: POST /auth/otp/verify {phone, code}
  else Google
    B->>A: GET /auth/google/start
    A-->>B: redirect to Google (state + PKCE in signed cookie)
    B->>A: GET /auth/google/callback?code&state
    A->>P: exchange code, verify ID token
  end
  A->>D: insert session (sha256(token)), revoke none
  A-->>B: Set-Cookie sid (HttpOnly) + csrf_token
  Note over B,A: Every later request: sid → session → user → membership(active studio) → capability check
```

## 5. Upload and delivery (built in the upload slice)

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant R as R2
  participant W as Worker
  participant AI as AI worker
  participant G as Google Drive
  B->>A: POST /uploads (function, files metadata)
  A-->>B: presigned multipart URLs (staging/)
  B->>R: PUT parts (resumable)
  B->>A: POST /uploads/{id}/complete
  A->>R: HEAD object (size, type)
  A->>W: enqueue make_web_copies, detect_faces, forward_to_drive
  W->>R: write thumb 400px + display 2048px
  AI->>R: read original; store faceprints
  W->>G: resumable upload to Wedding/Function
  G-->>W: file id
  W->>R: delete staging object
```

## 6. Payment (built in the subscriptions slice)

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant RZ as Razorpay
  B->>A: POST /billing/checkout {plan_id}
  A->>RZ: create order (amount computed server-side)
  A-->>B: order id + public key
  B->>RZ: Checkout
  RZ-->>B: payment_id + signature
  B->>A: POST /billing/checkout/verify
  A->>A: verify HMAC signature
  RZ->>A: webhook payment.captured
  A->>A: verify signature, dedupe by event id, enqueue processing
```

## 7. Deployment shape

The API, worker and frontend run as containers on AWS Mumbai. Beta runs on one Lightsail/EC2 host plus RDS; production splits them into ECS services. Cloudflare sits in front. Details are in [DEPLOYMENT](DEPLOYMENT.md).
