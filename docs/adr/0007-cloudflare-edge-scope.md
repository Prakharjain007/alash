# ADR 0007 — Cloudflare scope: R2, CDN and one image-delivery Worker

**Status:** Accepted (2026-11-09). The image-Worker part is superseded by [ADR 0013](0013-image-delivery-through-api.md) (images served by an API route behind the CDN).

## Context
Galleries serve thousands of images per event to phones on 4G. Images must stay private (signed), be watermarked according to studio settings, and be cheap to serve.

## Decision
- **R2:** private buckets for `staging/` and `web/` copies, accessed through the S3-compatible API with boto3.
- **CDN:** Cloudflare sits in front of the frontend and image delivery.
- **One Worker** (`edge/image-worker`, built in the gallery slice): it validates an HMAC-signed, expiring image URL issued by the backend, reads the object from R2, applies the watermark when the signature calls for it, and sets cache headers. It holds no business logic: the backend decides who may see what and encodes that in the signature.
- Neither the API nor the Next.js app runs on Workers.

## Why
Free R2 egress plus edge caching keeps gallery delivery cheap and fast. Keeping access decisions in FastAPI avoids duplicating business logic.

## Trade-offs
One more deployable (the Worker), and an HMAC key shared between the backend and the Worker, rotated through key IDs.

## Revisit when
Image transformations outgrow what a Worker can do (e.g. RAW previews). Those stay in backend workers.
