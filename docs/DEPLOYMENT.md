# Deployment

## Environments

| Env | Purpose | Database | Messaging | Storage |
| --- | --- | --- | --- | --- |
| development | Local work | Local Postgres `studio_dev` (port 5433) | Console outbox | Local disk |
| test | `pytest` | `studio_test`, rebuilt each run | Console | Temp dir |
| e2e | Playwright | `studio_e2e`, reset each run | Console | `.local/e2e-storage` |
| staging | Pre-release checks | RDS (small) | Resend/MSG91 test senders | R2 staging bucket |
| beta | First studios | Postgres container on the beta server, nightly dumps to R2 | Resend; SMS and WhatsApp `off` until approved | R2 production bucket |
| production | Live | RDS Mumbai, Multi-AZ when paying | Resend, MSG91, WhatsApp | R2 production bucket |

`app/core/config.py` refuses unsafe settings in staging and production (see SECURITY.md).

## Topology (beta → production)

```mermaid
flowchart LR
  CF[Cloudflare DNS + WAF + CDN] --> LB[AWS ALB, Mumbai]
  LB --> WEB[web: next start]
  LB -->|/health| API
  WEB -->|/api rewrite, private network| API[api: uvicorn]
  API --> RDS[(RDS PostgreSQL)]
  WK[worker: procrastinate] --> RDS
  API --> R2[(R2)]
  WK --> R2
```

- **Beta (ADR 0014):** one Oracle Cloud Always Free ARM server (4 cores, 24 GB, Mumbai or Hyderabad) running `deploy/docker-compose.yml`: `web`, `api`, `worker`, `worker-ai`, `db` (Postgres 18) and `tunnel` (cloudflared). Env from `deploy/.env.production.example` and `deploy/.env.example`; face models in `deploy/models/`. Public traffic arrives only through the Cloudflare tunnel; no inbound ports except SSH. ₹0/month within the free limits (setup: "Beta server on Oracle Cloud" below).
- **Production:** ECS Fargate services for `web`, `api` and `worker`. The API sits in private subnets and is reached only by `web` and the ALB health check. RDS is in private subnets. No NAT gateway: R2 and the providers are reached through public egress from the tasks' subnets.

## Configuration

Backend environment variables are listed in `backend/.env.example`. Production-only notes:

- `ENV=production`, `COOKIE_SECURE=true`, a 48+ character random `SECRET_KEY`, and `CORS_ORIGINS=["https://app.<domain>"]`.
- `FRONTEND_URL` and `API_PUBLIC_URL` are both the web origin (the browser reaches the API through it).
- Run uvicorn with `--proxy-headers --forwarded-allow-ips=<ALB and web subnet CIDRs>`.
- Frontend: `API_INTERNAL_URL=http://api.internal:8000` (read at build time for rewrites and at runtime for server components).

## Release steps

1. CI (`.github/workflows/ci.yml`): backend `ruff`, `mypy`, `pytest`, OpenAPI contract; frontend `eslint`, `tsc`, `vitest`, `next build`; then `playwright test`.
2. Build images: `backend` (API + worker share one image) and `frontend`.
3. Run migrations as a one-off task: `uv run alembic upgrade head`. Migrations must be backward compatible with the running version (expand, then contract).
4. Deploy `api` and `worker`, then `web`. ALB health checks use `/health/ready`.
5. Smoke test: sign in, open bookings, check `/health/ready`.

Rollback: redeploy the previous images. Never down-migrate in production; ship a fix-forward migration.

## Operations

- **Logs:** JSON to stdout, collected by CloudWatch/Better Stack; search by `request_id`.
- **Errors:** optional Sentry (`SENTRY_DSN`; errors only, free tier). Bodies, cookies, users, breadcrumbs and the codes/tokens in URLs are stripped (`app/core/observability.py`). Also alert on 5xx rate and readiness failures.
- **Client IP:** rate limits use `CLIENT_IP_HEADER=cf-connecting-ip` (set by Cloudflare, not forgeable through the tunnel). Never trust all proxies (`FORWARDED_ALLOW_IPS=*`): clients could forge their IP and skip rate limits.
- **Face model switch:** after changing `FACE_MODEL_VERSION`, run `uv run python scripts/reindex_faces.py --run` in the api container.
- **Backups:** beta: `deploy/backup.sh` nightly (pg_dump to R2 `backups/db/`, kept 7 days by a lifecycle rule; restore below). Production: RDS automated backups + PITR. Either way, a monthly restore drill.
- **Workers:** run `procrastinate worker` from the same image as two services: `worker` (`--queues=default,media,notifications`: uploads, Drive copies, folder ZIPs, messages) and `worker-ai` (`--queues=ai`: face detection and people regrouping), so face work never delays messages. Scale `worker-ai` out for big upload days.
- **Capacity:** the API runs `API_WORKERS` processes (default 2). Database connections: `API_WORKERS × (DB_POOL_SIZE + DB_MAX_OVERFLOW)` + the workers' pools must stay under the RDS limit (about 80–100 on small instances). Gallery images are `/api/v1/img/<token>.webp` links with `Cache-Control: public, max-age=86400, immutable`; the `.webp` ending puts them in Cloudflare's default cache (no cache rule needed), so repeat views are served at the edge and only cache misses reach the API (and AWS egress). Full view offers a 1280 px copy (made from the 2048 px one, then cached) that phones pick through `srcset`. Folder ZIPs are built by a job into R2 (`zips/<day>/…`, deleted after 2 days) and downloaded straight from R2, so their bytes never pass through the API or AWS egress.
- Periodic tasks: daily purge, Drive retry for quota-paused uploads, and hourly maintenance (selection reminders, task reminders, gallery expiry, pruning Remove-marked display copies).
- **Graceful shutdown:** uvicorn drains in-flight requests on SIGTERM; the lifespan disposes the DB pool; Procrastinate workers finish the current job before exiting.

## Beta server on Oracle Cloud


1. Pay As You Go account (₹0 within Always Free; stops idle reclaim). Region Mumbai or Hyderabad.
2. Instance: Ubuntu 24.04 (aarch64), shape `VM.Standard.A1.Flex`, 4 OCPU / 24 GB, 100–200 GB boot volume. Security list: SSH (22) from your IP only.
3. Docker Engine + compose plugin, 4 GB swap, `git clone`, face models into `deploy/models/`.
4. `cd deploy`, fill `.env` (from `.env.example`: `COMPOSE_PROFILES=db,tunnel`, `POSTGRES_PASSWORD`, `CLOUDFLARE_TUNNEL_TOKEN`) and `.env.production` (`DATABASE_URL=postgresql+asyncpg://studio:<POSTGRES_PASSWORD>@db:5432/studio`, `SMS_PROVIDER=off`, `WHATSAPP_PROVIDER=off` until approved).
5. `docker compose build && docker compose run --rm migrate && docker compose up -d`.
6. Model check: `docker compose run --rm --no-deps api uv run --no-sync python scripts/model_check.py`. Reference from the dev PC (x86, `alash-face-r2`): fingerprint `[-0.3472, -0.4184, -0.1953, -0.49]`, about 1.4 s per 2048 px photo. ARM should match to about 3 decimals.
7. Cron `30 21 * * * <repo>/deploy/backup.sh` (03:00 IST) and an R2 lifecycle rule deleting `backups/` after 7 days.

**Restore** (into an empty `db`): download a dump from R2 (`backups/db/…`), then
`docker compose exec -T db pg_restore -U studio -d studio --clean --if-exists --no-owner < <file>.dump`.

**Release:** `git pull && docker compose build && docker compose run --rm migrate && docker compose up -d`.

## External activation still required

| Service | What's needed |
| --- | --- |
| Google sign-in | OAuth client (web) with redirect `https://<domain>/api/v1/auth/google/callback`; consent screen brand verification |
| MSG91 | DLT-registered OTP template ID and auth key |
| Resend | Verified sending domain and API key |
| Cloudflare R2 | Bucket, API token with object read/write on that bucket, lifecycle rule for `staging/` |
| Google Drive + Picker | Same OAuth client with the `drive.file` scope; Picker API key (`GOOGLE_API_KEY`). Open question: whether a Picker selection grants file access under `drive.file` |
| WhatsApp Business Cloud API | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`; approved templates for every name in `TEMPLATES` (`app/integrations/whatsapp.py`) |
| Razorpay | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`; webhook URL `https://<domain>/api/v1/webhooks/razorpay` with the events `subscription.authenticated`, `.activated`, `.charged`, `.pending`, `.halted`, `.cancelled`, `.completed`, `payment.captured`, `refund.processed`. Razorpay plans are created on first checkout for each price (or set a plan id in /admin); changing a price in /admin makes a new one. Subscriptions work with cards and UPI AutoPay (enable both on the account) |
| Plans and prices | Set in /admin. The migration seeds clearly marked placeholder prices (`price_placeholder`), which production refuses to sell; saving a plan or pack in /admin confirms its price. `TRIAL_DAYS` (default 14) and `SUBSCRIPTION_GRACE_DAYS` (default 7, access after a failed renewal) |
| Platform GST invoices | `PLATFORM_LEGAL_NAME`, `PLATFORM_GSTIN`, `PLATFORM_STATE_CODE`, `PLATFORM_ADDRESS` |
| Face AI | Licensed ONNX detector and embedder files (`FACE_DETECTOR_MODEL`, `FACE_EMBEDDER_MODEL`, `FACE_MODEL_VERSION`) with `FACE_PROVIDER=onnx`. Use `ml/models/yunet.onnx` and the round 2 fine-tuned `ml/runs/round2/finetuned.onnx` (keep `finetuned.onnx.data` next to it), `FACE_MODEL_VERSION=alash-face-r2`, `FACE_THRESHOLD_SURE=0.62`, `FACE_THRESHOLD_MAYBE=0.44`. Changing the model version means re-detecting the events (faceprints are stored per model) |
| Encryption | `ENCRYPTION_KEY` (Fernet) for Drive refresh tokens |
| Liveness model | MediaPipe WASM is self-hosted from `public/mediapipe` (copied before dev and build); the Face Landmarker model loads from Google's model storage unless `NEXT_PUBLIC_FACE_LANDMARKER_URL` points at a self-hosted copy |
| AWS | RDS instance, Secrets Manager entries, ECS/Lightsail |
