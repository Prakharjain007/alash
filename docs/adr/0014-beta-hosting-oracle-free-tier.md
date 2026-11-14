# ADR 0014 — Beta hosted on Oracle Cloud Always Free, Postgres on the same server

**Status:** Accepted (2026-11-14, approved by the owner). For the beta only; amends the beta part of ADR 0002 and the "Infra" row in CLAUDE.md. Production plans (AWS Mumbai, RDS, ECS) are unchanged.

## Context
The beta starts with no paying studios. The planned AWS beta (Lightsail/EC2 + RDS) costs about ₹2,600–9,300 a month. Cost comes first (CLAUDE.md hard rule 3).

## Decision
- **Host:** one Oracle Cloud "Always Free" Ampere A1 server (ARM, up to 4 cores and 24 GB) in Mumbai or Hyderabad, on a Pay As You Go account (still ₹0 within the free limits, and free servers on such accounts aren't reclaimed for being idle).
- **Stack on it:** the same `deploy/docker-compose.yml` as before (web, api, worker, worker-ai, cloudflared), plus a `db` container (`postgres:18`, profile `db`). Every image is multi-arch; every Python wheel we use ships for linux/aarch64 on Python 3.14 (checked against `uv.lock`).
- **Backups:** `deploy/backup.sh` (cron, nightly) streams `pg_dump --format=custom` into `scripts/backup_db.py`, which stores it in R2 under `backups/db/`. An R2 lifecycle rule deletes them after 7 days, so a deleted event's faceprints don't live on in old copies for long.
- **Messaging until approvals arrive:** `SMS_PROVIDER=off` and `WHATSAPP_PROVIDER=off` are allowed in production. Phone sign-in is hidden (`GET /auth/methods`), guests sign in with Google, and WhatsApp notifications are skipped before they're queued.
- Data stays in India (Oracle Mumbai/Hyderabad, R2 with the APAC hint, studios' own Drive).

## Trade-offs
- No managed database: we own backups, upgrades and restore drills.
- Free ARM capacity in Indian regions is often unavailable; creating the server may need retries.
- The face model was benchmarked on x86. ONNX Runtime on ARM can give tiny numeric differences, so the server is checked with `scripts/face_e2e_check.py` before studios are invited.
- No SLA and weak support on the free tier.

## Revisit when
Paying studios arrive, the server runs out of CPU on upload days, or Oracle reclaims or limits the account. Moving is a compose redeploy: drop the `db` profile, restore the latest dump into RDS, and point `DATABASE_URL` at it.
