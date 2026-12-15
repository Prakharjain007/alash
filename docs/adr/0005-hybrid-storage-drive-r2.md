# ADR 0005 — Hybrid storage: originals in the studio's Google Drive, web copies in R2

**Status:** Accepted (2026-11-09). Upload path superseded by ADR 0018 (2026-12-15): booking originals go straight from the browser to Drive.

## Context
One wedding is 50–300 GB of JPEG + RAW. Hosting originals ourselves would dominate cost, and AWS egress (about ₹9/GB) makes moving bytes through AWS expensive.

## Alternatives
1. Host everything in S3. Simple, but storage and egress are expensive.
2. Host everything in R2. No egress fees, but storage cost grows with every wedding forever.
3. **Originals in the studio's own Google Drive; only thumbnails and display copies in R2.** Chosen.

## Decision
- Upload path: browser → R2 `staging/` (presigned multipart, kept for hours) → worker makes a 400 px thumbnail and a 2048 px display copy (AVIF/WebP) → face AI reads the original → worker forwards the original to Drive (resumable upload, backoff) → the staging copy is deleted only after Drive confirms.
- Drive uses only the `drive.file` scope (app-created folders), which avoids Google's restricted-scope security assessment.
- Folders mirror `<Wedding>/<Function>/`. Exports go to `<Wedding>/Selected/<Function>/`.
- Watermarks are applied at delivery time and never stored.
- Lifecycle: delete display copies of photos marked Remove once selection closes; free-plan galleries expire after 30 days; expiry deletes web copies and faceprints but never Drive originals.

## Why
Lowest running cost: R2 has free egress, and the studio pays for its own Drive storage.

## Trade-offs
We depend on Drive quotas and API availability, so Drive uploads are queued per studio and spread across days. A studio that disconnects Drive can't upload until it reconnects.

## Security and performance
R2 buckets are private, and every read goes through a short-lived signed URL or the image Worker (ADR 0007). Drive refresh tokens are encrypted at rest.

## Revisit when
Google starts charging for API overage, or studios ask for hosted originals (planned as the paid 1.1 add-on).
