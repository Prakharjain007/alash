# Database design

PostgreSQL, accessed only by the backend through SQLAlchemy 2 (async). Every change is an Alembic migration in `backend/app/database/migrations/versions/`. Conventions:

- **IDs:** UUIDv7 primary keys (time-ordered, index-friendly, no count leakage).
- **Tenancy:** every tenant table has `studio_id` and is always filtered by it (ADR 0008).
- **Money:** `BIGINT` paise. **Time:** `timestamptz` UTC; event dates are `date` + `time` (ADR 0009).
- **Secrets:** tokens and OTPs are stored only as SHA-256 hashes; passwords as Argon2id.
- **Names:** constraint names are generated from the naming convention in `app/database/base.py`.

## Entity relationships (S1 core)

```mermaid
erDiagram
  users ||--o{ sessions : has
  users ||--o{ auth_tokens : has
  users ||--o{ memberships : "belongs via"
  studios ||--o{ memberships : has
  studios ||--o{ invitations : sends
  studios ||--o{ clients : owns
  studios ||--o{ crew_members : owns
  studios ||--o{ orders : owns
  clients ||--o{ orders : books
  orders ||--|{ event_functions : "has 1..20"
  orders ||--o{ order_contacts : "has 0..2"
  event_functions ||--o{ function_crew : assigns
  crew_members ||--o{ function_crew : "assigned to"
  event_functions ||--o{ function_staff : assigns
  memberships ||--o{ function_staff : "assigned to"
  studios ||--o{ audit_logs : records
  sessions }o--|| studios : "active studio"
```

## Tables

| Table | Purpose | Key constraints and indexes |
| --- | --- | --- |
| `users` | People who sign in | Partial unique indexes on `email`, `phone`, `google_sub` (when not null) |
| `sessions` | Opaque session tokens (hashed) | Unique `token_hash`; index `user_id`; `active_studio_id` FK `SET NULL` |
| `auth_tokens` | Email verification and password reset | Unique `token_hash`; single use (`used_at`); 30-minute expiry |
| `otp_codes` | Phone sign-in codes | Index `phone`; 10-minute expiry; `attempts` ≤ 5 |
| `studios` | Tenants | — |
| `memberships` | User ↔ studio with role | Unique `(studio_id, user_id)`; status active/removed |
| `invitations` | Pending team invites | Unique `token_hash`; partial unique open invite per `(studio_id, email)` |
| `clients` | Families/couples | Indexes `(studio_id, full_name)`, `(studio_id, phone)` |
| `crew_members` | Freelancer master list | Index `(studio_id, name)`; check rate ≥ 0 |
| `orders` | Bookings | FK `client_id RESTRICT`; check `0 ≤ advance ≤ total`; index `(studio_id, status, created_at)` |
| `event_functions` | Functions of a booking | Index `(studio_id, event_date)` (clash checks, calendar); FK `order_id CASCADE` |
| `function_crew` | Crew per function | PK `(function_id, crew_member_id)`; index `(studio_id, crew_member_id)`; crew FK `RESTRICT` |
| `function_staff` | Team members per function | PK `(function_id, membership_id)`; index `membership_id` (staff visibility) |
| `order_contacts` | 1–2 POCs | Index `order_id` |
| `audit_logs` | Security and business audit trail | Indexes `(studio_id, created_at)`, `(actor_user_id, created_at)` |
| `rate_limit_buckets` | Fixed-window counters | PK `(key, window_start)`; purged daily |
| `procrastinate_*` | Job queue (library-owned) | Created by the pinned Procrastinate migration |
| **S2 billing** | | |
| `business_profiles` | Letterheads: GSTIN, state, numbering sequences | One default per studio |
| `invoices`, `invoice_lines`, `invoice_revisions` | GST invoices with per-line rates and saved revisions | Unique `(business_profile_id, number)`; amounts in paise |
| `payments` | Money received (advance, invoice payments), receipt numbers | Replaces the old `orders.advance_paise` (data migration) |
| `expenses` | Order and studio expenses, crew and team payouts | Indexed by studio and date |
| `quotations`, `quotation_versions` | Uploaded quote PDFs with version history | The share link serves the latest version |
| `share_links` | Public tokens for quote, invoice and receipt PDFs | Hashed token, revocable |
| **S3 media** | | |
| `drive_connections` | Studio Google Drive link (Fernet-encrypted refresh token) | One per studio |
| `photo_folders` | Folders, one per function by default | Created under a booking row lock (no duplicates) |
| `photos` | Upload state, web copy keys, Drive file id, `faces_status` | Indexed by folder and by Drive state |
| **S4 gallery** | | |
| `galleries` | One per booking: access, theme, selection rules, expiry, export state | Unique `order_id`, `code`, `guest_code` |
| `gallery_selectors`, `gallery_picks`, `gallery_views` | Who chooses, their marks and comments, view log | One pick per selector and photo |
| **S5 faces and guests** | | |
| `faces` | One row per detected face: box, float16 embedding, model name and version (ADR 0012) | Scoped to one booking; deleted on expiry |
| `people` | Clusters for the studio's people view | Scoped to one booking |
| `guests`, `guest_matches` | Signed-in guests (consent time and version) and matched photo ids with tier | Cascade on "Forget me" |
| **S6 business** | | |
| `plans`, `ai_packs` | Catalogue; prices NULL until the admin sets them | Unique `code` |
| `subscriptions` | One per studio: plan, status, trial end, AI credits | Unique `studio_id`; race-safe insert |
| `platform_payments`, `payment_events`, `platform_invoice_counters` | Razorpay payments, webhook idempotency, PLT/FY invoice numbers | Unique `(provider, event_id)` |
| `tasks`, `leads` | CRM follow-ups with reminders; enquiries from galleries, the guest page and the portfolio | Indexed by studio |
| `notifications`, `message_logs` | In-app bell; delivery log for email, SMS and WhatsApp | Indexed by studio and time |

## Query patterns that drive indexes

| Query | Index used |
| --- | --- |
| Clash check: functions in studio on dates X | `ix_event_functions_studio_date` |
| Calendar range | `ix_event_functions_studio_date` |
| Staff visibility: functions assigned to membership M | `ix_function_staff_membership` |
| Crew in use / crew clash | `ix_function_crew_studio_crew` |
| Session lookup per request | unique `token_hash` |

Booking detail loads with `selectinload` chains (one query per relationship level, never N+1). Relationships are declared `lazy="raise"`, so an accidental lazy load fails loudly in tests.

## Migrations

```bash
cd backend
uv run alembic revision --autogenerate -m "describe change"   # review the generated file
uv run alembic upgrade head
```

The test suite rebuilds its database from migrations on every run, so a broken migration fails the tests. Procrastinate's schema is pinned as SQL (`migrations/sql/procrastinate_3_10_0.sql`); a library upgrade adds a new revision with its upgrade SQL.

## Backups and retention

RDS automated backups with point-in-time recovery (7–35 days). Auth data is purged daily: expired sessions, tokens and OTP codes. Face data retention rules arrive with S5 (STORAGE_DESIGN.md).
