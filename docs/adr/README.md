# Architecture Decision Records

Each ADR records one decision: context, alternatives, choice, trade-offs and when to revisit it. New decisions get the next number. A changed decision gets a new ADR that supersedes the old one; old ADRs are only edited to mark them superseded.

| # | Decision | Status |
| --- | --- | --- |
| [0001](0001-modular-monolith-fastapi-nextjs.md) | Modular monolith: FastAPI backend + Next.js frontend | Accepted |
| [0002](0002-postgres-rds-sqlalchemy-alembic.md) | PostgreSQL on AWS RDS Mumbai, SQLAlchemy 2 async, Alembic | Accepted |
| [0003](0003-postgres-job-queue-procrastinate.md) | Postgres-backed job queue (Procrastinate) | Accepted |
| [0004](0004-session-cookie-auth-csrf.md) | Opaque session cookies + CSRF double-submit, same-origin via Next.js rewrites | Accepted |
| [0005](0005-hybrid-storage-drive-r2.md) | Hybrid storage: originals in studio Google Drive, web copies in R2 | Accepted |
| [0006](0006-self-hosted-face-ai.md) | Self-hosted CPU face AI behind a provider interface | Accepted |
| [0007](0007-cloudflare-edge-scope.md) | Cloudflare scope: R2, CDN, one image-delivery Worker | Accepted; image Worker superseded by 0013 |
| [0008](0008-multi-tenancy-studio-scope.md) | Multi-tenancy by studio_id with the active studio on the session | Accepted |
| [0009](0009-money-and-time.md) | Money as integer paise; time stored UTC, shown IST | Accepted |
| [0010](0010-openapi-typed-client.md) | OpenAPI is the contract; generated TypeScript client | Accepted |
| [0011](0011-razorpay-server-controlled.md) | Razorpay with server-side orders and idempotent webhooks | Accepted |
| [0012](0012-face-embeddings-storage-and-search.md) | Face embeddings as float16 rows, per-event in-memory search; pgvector later | Accepted |
| [0013](0013-image-delivery-through-api.md) | Images served by the API behind the CDN, no image Worker | Accepted |
| [0014](0014-beta-hosting-oracle-free-tier.md) | Beta on Oracle Cloud Always Free (ARM), Postgres on the same server | Accepted (beta only) |
| [0015](0015-antd-and-daisyui-for-booking-surfaces.md) | Ant Design (+ dayjs) and prefixed daisyUI alongside shadcn, scoped to booking surfaces | Accepted |
| [0016](0016-html-to-pdf-documents.md) | Billing documents from HTML templates rendered by WeasyPrint, replacing ReportLab | Accepted |
| [0017](0017-photo-shares-without-bookings.md) | Photo shares: photos without a booking, picked in an in-app folder browser | Accepted |
| [0018](0018-uploads-straight-to-drive.md) | Booking uploads go straight from the browser to the studio's Drive | Accepted |
| [0019](0019-assistant-qwen-first-haiku-fallback.md) | Assistant model: Qwen first, Haiku fallback | Proposed |
