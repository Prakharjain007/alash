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
- The browser sends 64 MB chunks; after a drop or reload it asks Google how much arrived and sends the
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

## Keeping the line full (2026-12-23)
The studio's own upload speed is the hard limit; the app's job is to never leave it idle. Research,
options turned down and measurements: `docs/research/faster-drive-uploads.md`.
- A photo's original, web copies and MD5 go side by side, and upload slots are asked for up to ten
  files at a time, ahead of need. Complete waits for all three.
- Decoding and hashing run in Web Workers, so a hidden tab keeps its speed. Browsers without
  OffscreenCanvas do the work on the page, as before.
- The number of files sent at once (2 to 12, Slate Cull 2 to 8) is found by measuring the line:
  `uploads/pace.ts` in the browser, `cull/pace.py` in Slate Cull. Rate limits and drops halve it. New
  files start at most three a second, because Drive accounts start refusing somewhere above that
  (unofficial).
- The API checks a Drive's root folder once per ten minutes instead of once per file, opens a batch's
  sessions four at a time and keeps its connections to Google open. When Google says a folder is gone,
  it is made again and the open is retried once.
- Slate Cull sends several photos in parallel, one kept-open connection each.
- Resuming is unchanged: same sessions, same saved progress. Browser chunks went from 16 to 64 MB
  after `backend/scripts/drive_upload_bench.py` showed on a real Drive (2026-12-24) that Google keeps
  the part of a cut chunk that arrived. Slate Cull stays at 16 MB: it holds each chunk in memory.

## Update 2026-12-24: photos that look after themselves

- A photo whose tries keep failing steps aside and comes back by itself (15 s, growing to 10 min, for
  about four and a half hours) while the others carry on. Bytes getting through restart the count, so a line
  that keeps cutting out never runs out of tries. Full Drives and refused files still need the studio.
- "Uploaded" means checked with Google (folder, size, MD5 when the browser could compute it). The banner
  counts those, says when all have arrived, and shows failures on every page.
- A re-picked file is checked with the API, not this browser's memory, so one deleted since is sent again.
- One tab sends a photo at a time (Web Locks). A photo Google already has whole when the tab closed is
  finished on return without its file.
- `frontend/tests/unit/upload-bad-network.test.ts` runs 60 photos through drops, lost answers, damage, an
  outage and a reload, and compares every byte.
- Share links use the same queue (`UploadManager` with the shares API behind it), so they resume, retry and
  report like booking photos. A share photo whose browser couldn't make web copies gets them from the server.
- Hourly, `media/rescue.py` asks Google about uploads nobody confirmed (older than an hour) and finishes
  those that arrived whole by folder, name and size; the browser's MD5 isn't known there. Only what Google
  doesn't have is dropped after the resume window, and not while Google can't be asked (up to 14 more days).

## Trade-offs
No Drive connected means no uploads (the studio is asked to connect one). Uploading stops when the
browser closes, as before. Google's per-user daily upload limit (750 GB) now applies at upload time.
