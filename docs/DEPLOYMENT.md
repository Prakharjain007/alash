# Deployment

## Environments

| Env | Purpose | Database | Messaging | Storage |
| --- | --- | --- | --- | --- |
| development | Local work | Local Postgres `studio_dev` (port 5433) | Console outbox | Local disk |
| test | `pytest` | `studio_test`, rebuilt each run | Console | Temp dir |
| e2e | Playwright | `studio_e2e`, reset each run | Console | `.local/e2e-storage` |
| staging | Pre-release checks | RDS (small) | Resend/MSG91 test senders | R2 staging bucket |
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

- **Beta:** one Lightsail/EC2 instance running `web`, `api` and `worker` containers with Docker Compose (`deploy/docker-compose.yml`, env from `deploy/.env.production.example`, face models in `deploy/models/`), plus RDS. Public traffic arrives only through a Cloudflare tunnel; the API port is never published. About ₹1,000–2,200/month plus RDS.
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
- **Backups:** RDS automated backups + PITR; a monthly restore drill into staging.
- **Workers:** run `procrastinate worker` from the same image as two services: `worker` (`--queues=default,media,notifications`: uploads, Drive copies, folder ZIPs, messages) and `worker-ai` (`--queues=ai`: face detection and people regrouping), so face work never delays messages. Scale `worker-ai` out for big upload days.
- **Capacity:** the API runs `API_WORKERS` processes (default 2). Database connections: `API_WORKERS × (DB_POOL_SIZE + DB_MAX_OVERFLOW)` + the workers' pools must stay under the RDS limit (about 80–100 on small instances). Gallery images are `/api/v1/img/<token>.webp` links with `Cache-Control: public, max-age=86400, immutable`; the `.webp` ending puts them in Cloudflare's default cache (no cache rule needed), so repeat views are served at the edge and only cache misses reach the API (and AWS egress). Full view offers a 1280 px copy (made from the 2048 px one, then cached) that phones pick through `srcset`. Folder ZIPs are built by a job into R2 (`zips/<day>/…`, deleted after 2 days) and downloaded straight from R2, so their bytes never pass through the API or AWS egress.
- Periodic tasks: daily purge, Drive retry for quota-paused uploads, and hourly maintenance (selection reminders, task reminders, gallery expiry, pruning Remove-marked display copies).
- **Graceful shutdown:** uvicorn drains in-flight requests on SIGTERM; the lifespan disposes the DB pool; Procrastinate workers finish the current job before exiting.

## External activation still required

| Service | What's needed |
| --- | --- |
| Google sign-in | OAuth client (web) with redirect `https://<domain>/api/v1/auth/google/callback`; consent screen brand verification |
| MSG91 | DLT-registered OTP template ID and auth key |
| Resend | Verified sending domain and API key |
| Cloudflare R2 | Bucket, API token with object read/write on that bucket, lifecycle rule for `staging/` |
| Google Drive + Picker | Same OAuth client with the `drive.file` scope; Picker API key (`GOOGLE_API_KEY`). Open question: whether a Picker selection grants file access under `drive.file` |
| WhatsApp Business Cloud API | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`; approved templates for every name in `TEMPLATES` (`app/integrations/whatsapp.py`) |
| Razorpay | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`; webhook URL `https://<domain>/api/v1/webhooks/razorpay`; a Razorpay plan id per subscription plan (set in /admin) |
| Plans and prices | Set in /admin (prices stay NULL until decided, so nothing is buyable) |
| Platform GST invoices | `PLATFORM_LEGAL_NAME`, `PLATFORM_GSTIN`, `PLATFORM_STATE_CODE`, `PLATFORM_ADDRESS` |
| Face AI | Licensed ONNX detector and embedder files (`FACE_DETECTOR_MODEL`, `FACE_EMBEDDER_MODEL`, `FACE_MODEL_VERSION`) with `FACE_PROVIDER=onnx`. Use `ml/models/yunet.onnx` and the round 2 fine-tuned `ml/runs/round2/finetuned.onnx` (keep `finetuned.onnx.data` next to it), `FACE_MODEL_VERSION=alash-face-r2`, `FACE_THRESHOLD_SURE=0.62`, `FACE_THRESHOLD_MAYBE=0.44`. Changing the model version means re-detecting the events (faceprints are stored per model) |
| Encryption | `ENCRYPTION_KEY` (Fernet) for Drive refresh tokens |
| Liveness model | MediaPipe WASM is self-hosted from `public/mediapipe` (copied before dev and build); the Face Landmarker model loads from Google's model storage unless `NEXT_PUBLIC_FACE_LANDMARKER_URL` points at a self-hosted copy |
| AWS | RDS instance, Secrets Manager entries, ECS/Lightsail |
