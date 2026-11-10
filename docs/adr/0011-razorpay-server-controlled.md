# ADR 0011 — Razorpay with server-side orders and idempotent webhooks

**Status:** Accepted (2026-11-09). Implemented in the subscriptions slice.

## Context
Studios pay for plans and AI event packs through Razorpay (cards, UPI, UPI AutoPay). A payment must never be marked successful on the browser's word alone.

## Alternatives
Client-side checkout trusting the success callback (rejected); Stripe (weaker UPI AutoPay support in India).

## Decision
- The backend computes the amount and creates the Razorpay order or subscription. The client never sends an amount.
- Checkout success is verified server-side with the HMAC signature over `razorpay_order_id|razorpay_payment_id` before anything is marked paid.
- `POST /api/v1/webhooks/razorpay` verifies `X-Razorpay-Signature` against the raw body. Events are stored in `payment_events` with a unique `(provider, event_id)`, so replays are no-ops. Processing runs as a job.
- Payment state machine: `created → authorized → captured | failed | refunded`. A daily reconciliation job compares stored state with the Razorpay API.
- Test-mode keys in development and CI; live keys only from the production secret store.

## Why
The server is the only authority on what was paid, and duplicate webhooks can't double-apply.

## Trade-offs
Webhook handling adds a table and a job. It's worth it.

## Revisit when
Another payment provider is added; the integration sits behind `app/integrations/payments/`.
