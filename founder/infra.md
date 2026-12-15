# Infra plan: fast, always up, cheap (13 Dec 2026)

Made with the ECC `production-audit` lens on the repo (`deploy/`, `docs/DEPLOYMENT.md`, `docs/OPTIMISATION_AUDIT.md`,
`app/features/faces`, `gallery/images.py`, `gallery/public.py`). Prices marked **est.** are estimates to confirm
before buying. Changing production from AWS ECS + RDS to the plan below changes CLAUDE.md's Infra row and ADR 0002,
so it needs the owner's approval and a new ADR before anything is built.

**Production audit: 62/100, risky for a paid launch on today's single free server.** The app code is strong
(tests, health checks, rate limits, signed media, idempotent payment webhooks). The risks are capacity and
recovery: one free server with no SLA, a database on the same box with only nightly dumps, face jobs that can
starve the app in wedding season, and no uptime alert.

## 1. What users must never feel (targets)

| Promise | Target | How it's measured |
|---|---|---|
| The app is up | 99.9% a month (about 43 min of downtime) | External uptime check on `/health/ready` every minute |
| Studio pages feel instant | API p95 under 300 ms, page load under 2 s on desktop | Sentry performance (free tier), access logs |
| Galleries open fast on a ₹8k Android over 4G | First photos under 2.5 s (LCP), scrolling never waits | Lighthouse mobile run before each release, `cf-cache-status: HIT` over 90% |
| Uploads never stall | Thumbnails ready within 2 min of upload, faces within 2 h in peak season | Queue depth and job-age alert |
| Find Me answers quickly | Under 5 s from selfie to photos | API timing on the match route |
| Data is never lost | At most 5 min of data lost (RPO), back up within 1 h (RTO) | Monthly restore drill |

## 2. The setup, in three stages

The rule: **app and face AI never share a CPU once studios pay**, and **the database is never only on one disk**.

### Stage A: beta, 0–30 studios (now): about ₹500 a month
- The current Oracle Always Free ARM server (4 cores, 24 GB) running the compose file as it is.
- Add, free: an external uptime monitor (Better Stack or UptimeRobot free) on `/health/ready`; Sentry free
  tier on (`SENTRY_DSN`); continuous WAL archiving to R2 (wal-g or pgBackRest) on top of the nightly dump, so
  RPO drops from 24 h to minutes.
- Cost: R2 above the free 10 GB plus backups (**est.** ₹300–700).

### Stage B: paid launch, 30–300 studios: about ₹7,000 a month (est.)
| Box | Runs | Size | Cost/month (est.) |
|---|---|---|---|
| App server (Oracle paid A1, Mumbai) | web, api, worker, Postgres primary, cloudflared | 4 cores, 24 GB (free allowance) | ₹0 |
| Standby server (Oracle paid A1, Hyderabad) | Postgres streaming replica, a second cloudflared connector, warm copies of web and api | 2 cores, 12 GB | ₹2,500 |
| AI server (Oracle preemptible A1, or any cheap spot CPU) | `worker-ai` only, started when the `ai` queue has work, stopped when empty | 8 cores, 16 GB while running | ₹1,500–3,000 in season, near ₹0 off-season |
| R2 (web copies, staging, backups, WAL) | | about 200–400 GB | ₹500–1,000 |
| Email (Resend), monitoring, Sentry | | free to entry tiers | ₹500–1,000 |

- Failover: if the app server dies, promote the Hyderabad replica (`pg_ctl promote`), start web and api
  there; cloudflared on both boxes means Cloudflare already routes to the live one. Practise it once a month.
- Why not AWS ECS + ALB + RDS Multi-AZ (the current production plan, about ₹25,000 a month): it buys the same
  99.9% at three to four times the cost before the first paying studio. Revisit at Stage C.

### Stage C: 300+ studios: about ₹20,000–25,000 a month (est.)
- Postgres moves to its own box (or managed: RDS db.t4g.medium Mumbai, or a managed Postgres in India) with a
  replica; two app servers behind the same Cloudflare tunnel; 2–4 AI workers in season.
- At 300 studios × even ₹4,000 a year, revenue is about ₹1 lakh a month, so this is 20–25% of revenue and
  falling.

## 3. Fixes that make it fast (in order)

| # | Fix | Why users feel it | Effort |
|---|---|---|---|
| 1 | **Cheaper face detection**: one 2048 px pass; tiles only on group shots (first pass finds more than about 6 faces or any face under 64 px); no mirror pass on tiles; download the original once and share it with resizing and the Drive copy | Faces ready in hours, not a day, in peak season, and AI cost falls about 10–25× | M, benchmark recall first on the ML test set |
| 2 | **Short transactions in jobs**: claim the photo (set `processing`, commit), do downloads and compute outside any transaction, write results in a second short one (`faces/service.py:84`, `media/processing.py:93`) | Stops locks and pool exhaustion that make the app hang during uploads | S |
| 3 | **Index `faces.person_id`** and the other unindexed foreign keys from the audit | "Regroup people" on a big wedding finishes in seconds instead of hanging | S (one migration) |
| 4 | **Send `/api/*` straight to FastAPI** with a cloudflared ingress rule, not through the Next.js rewrite | Every API call and every image skips a hop | S |
| 5 | **Originals by link, not through memory** (`gallery/public.py:663-672`): presigned R2 link while in staging; for Drive, copy to a short-lived R2 object in a job and hand out the link (the ZIP pattern) | A few family downloads can no longer exhaust the server's RAM | M |
| 6 | **JPEG draft decode** (`source.draft`) before resizing | 3–4× faster thumbnails | S |
| 7 | Public gallery JS diet (audit items 9–10): move `FaceCrop` out of the studio panel, lazy-load the date picker and Enquire dialog | About 70–90 KB less JS on `/g/[code]`, faster on cheap phones | S |
| 8 | Self-host the liveness model (audit item 11) behind Cloudflare | Find Me opens faster and works on bad networks | S |

## 4. Never surprised: monitoring and alerts (all free tiers)

- Uptime: `/health/ready` and one public gallery URL, every minute, alert to WhatsApp or SMS and email.
- Errors: Sentry for api, worker and web; alert on any new error and on 5xx above 1%.
- Queue: a periodic task logs queue depth and oldest job age per queue; alert when `media` jobs are older than
  10 min or `ai` older than 3 h.
- Disk, CPU and RAM: node exporter, or the Oracle console alarms (free), at 80%.
- Status page (Better Stack free): tells studios "we know" before they message you.

## 5. Peak season (November to February) runbook

- Two weeks before: start the AI server pool, raise `worker-ai` count, run a restore drill, check R2 and disk
  headroom.
- Every release: deploy outside 6 pm to 11 pm IST (when studios and families use it most), never on a
  Saturday or Sunday in season, and redeploy the previous image to roll back.
- Big events: a studio can mark a wedding "big" (over 10k photos) so its face jobs are spread overnight.

## 6. Cost per wedding after the fixes (estimates for the CFO model)

| Item | Now (est.) | After fixes (est.) | Reasoning |
|---|---:|---:|---|
| Web copies in R2 for a year (5,000 photos, thumb + one 1280–1600 px copy) | ₹60 | ₹25 | about 0.3 MB a photo × 5,000 = 1.5 GB × about ₹1.3 per GB-month × 12; drop the stored 2048 px copy |
| Face AI compute | about ₹100–130 | ₹5–15 | 1–3 CPU-seconds a photo instead of about 30–60; cheap ARM or spot CPU |
| WhatsApp for guests | about ₹40–60 | ₹0–15 | no-sign-in guest search (approved), guest-started chats are free service messages; studio-started templates about ₹0.12 each |
| **Selection-only wedding** | ₹60 | **₹25** | |
| **Wedding with Find Me** | ₹175 | **₹45** (₹60 with WhatsApp delivery) | |

Measure these on the first live beta wedding (the admin cost dashboard already counts faces, messages and
storage) and replace the estimates.

## 7. Next action

Fix 1 (face detection cost) with a recall benchmark on the local test set, because it decides both the AI price
and how fast faces are ready in season. Then fixes 2–4, which are small and remove the most likely "the app is
slow" complaints.
