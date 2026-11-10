# ADR 0013 — Images served by the API behind the CDN (no image Worker)

**Status:** Accepted (2026-11-09, approved by the owner). Supersedes the image-Worker part of ADR 0007.

## Context
Galleries serve thousands of images per event to phones on 4G. Images must stay private (signed), be watermarked according to studio settings, and be cheap to serve.

## Decision
- **R2:** private buckets for `staging/` and `web/` copies, accessed through the S3-compatible API with boto3.
- **CDN:** Cloudflare sits in front of the frontend and the API.
- **Image delivery:** `GET /api/v1/img/{token}` (`app/features/gallery/images.py`). The backend issues an HMAC-signed, expiring token that names the object key and whether to watermark. The route verifies it, reads the WebP copy, draws the watermark on the fly when asked (Pillow), and returns it with long `Cache-Control` headers keyed on the token, so Cloudflare caches each signed URL at the edge. Access decisions stay in FastAPI.
- No Worker, and no business logic at the edge.

## Why not the Worker
The Worker would duplicate the signing and watermark code in a second language and runtime and add a second deployable, for a gain (edge compute) that CDN caching of signed URLs already gives for repeat views. Watermarks are applied on the fly and never stored (CLAUDE.md).

## Trade-offs
First views of each image go through the API (CPU for watermarking, and R2-to-API traffic, which R2 does not charge for). Tokens rotate when they expire, so cache hit rates depend on token lifetime (currently one hour for gallery pages).

## Revisit when
API CPU for image delivery becomes a cost or latency problem at peak (for example, a large wedding gallery opened by hundreds of guests at once). Then move the same verify-and-watermark logic into a Cloudflare Worker reading R2 directly.
