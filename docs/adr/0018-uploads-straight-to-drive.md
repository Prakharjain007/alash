# ADR 0018: Booking uploads go straight from the browser to the studio's Drive

**Status:** Accepted (2026-12-15). Amends the upload path in ADR 0005; the rest of ADR 0005 stands.

## Context
ADR 0005 sent every original through R2 staging, then a worker forwarded it to Drive. That moved every
byte twice, needed R2 room for whole weddings in transit, and a slow forward left originals out of the
studio's Drive for hours. A live test on two spare Google accounts (2026-12-15, synthetic files, all
deleted after) showed a browser can send to a Drive resumable session the API opens for our origin, and
resume it after a drop. Plan and options: `docs/research/direct-to-drive-uploads-plan.md` (option B,
owner's choice, no R2 fallback).

## Decision
- The API opens a Drive resumable session for each original (`drive.file`, the studio's token stays on
  the server) and hands the browser only the session URL, which can write that one file.
- The browser sends 16 MB chunks; after a drop or reload it asks Google how much arrived and sends the
  rest. Session URL and progress live in IndexedDB.
- The browser makes the 400 px and 2048 px WebP copies and puts them to signed R2 URLs. When it can't
  (RAW, HEIC, low memory), the worker makes them from the original read back from Drive.
- On complete the API checks Drive's parent, size, trashed flag and MD5 against the browser's MD5; a
  damaged file is deleted and sent again.
- Drive problems: a full Drive is marked and new uploads move to the next connected Drive (when the
  studio allows spill-over); the daily limit skips that Drive; a revoked login is marked, alerted once
  and skipped. Same name and size in a folder is never sent twice.
- Face AI reads the original from Drive. While Drive can't be reached it waits (retried hourly) up to 7
  days, then falls back to the display copy.

## Desktop culling app (2026-12-16)
- Slate Cull uses the same sessions through its own routes (`/cull/folders/{id}/drive-uploads`,
  `/cull/photos/{id}/restart`, `/cull/photos/{id}/complete`): 16 MB chunks, `bytes */size` after a
  drop or restart, MD5 on complete, restart on full/busy/gone/corrupt, and it makes the two WebP web
  copies itself. Older releases get `409 cull_update_required` and are asked to update.
- R2 staging is gone: `forward_to_drive`, the multipart upload code and `photos.staging_key` were
  removed. The migration that drops the column refuses to run while any photo is still staged, so the
  previous release must finish forwarding first. Drive Picker imports are processed from Drive too.

## Not changed (yet)
- Web copies are made on the page's thread, two at a time; a Web Worker (OffscreenCanvas) would keep a
  hidden tab quicker.

## Trade-offs
No Drive connected means no uploads (the studio is asked to connect one). Uploading stops when the
browser closes, as before. Google's per-user daily upload limit (750 GB) now applies at upload time.
