# ADR 0003 — Postgres-backed job queue (Procrastinate)

**Status:** Accepted (2026-11-09)

## Context
Uploads trigger thumbnails, face detection and forwarding to Google Drive. Drive forwarding can pause for a day when the 750 GB/day quota is hit. We also send emails, SMS and WhatsApp reminders, and build exports. Jobs must survive restarts, retry with backoff, and never run twice in harmful ways.

## Alternatives
1. **Redis + Celery/RQ/arq.** Proven at very high volume, but adds a stateful service to run, secure, back up and pay for.
2. **Procrastinate**: a PostgreSQL queue using `SELECT … FOR UPDATE SKIP LOCKED` and LISTEN/NOTIFY. Chosen.
3. **A cloud queue (SQS).** Cheap, but job state then lives in a second system and local development gets harder.

## Decision
Use Procrastinate on the main PostgreSQL database. Workers run as a separate process (`procrastinate worker`) from the same image. Feature code will enqueue through a thin facade (`app/jobs/queue.py`, added with the first feature that enqueues work in S3) and never import Procrastinate directly, so the queue can be swapped without touching features. Today the only job is the daily auth-data purge in `app/jobs/tasks.py`.

- Retries use exponential backoff. Tasks are idempotent: they check state before acting.
- Queueing locks prevent duplicate jobs for the same resource (e.g. one Drive-forward job per photo).
- Scheduled jobs (daily reminders, expiry cleanup) use Procrastinate periodic tasks.
- Separate queues (`default`, `media`, `ai`, `notifications`) let workers scale per queue.

## Why
Jobs can be enqueued in the same transaction as the data that caused them, so no job is lost and none is orphaned. No new infrastructure. The queue handles far more jobs per second than V1 needs.

## Trade-offs
Queue load lands on the main database, so bulk enqueues (5,000 photos per function) are batched.

## Revisit when
Queue polling noticeably affects database latency, or jobs exceed about 1M per day. Then move to Redis or SQS behind the same `enqueue` interface.
