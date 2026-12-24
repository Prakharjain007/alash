# Plan: booking uploads go straight from the browser to the studio's Drive

Status: built 2026-12-15 (ADR 0018) on the owner's go. Not done from this plan: the Web Worker for
web copies (done 2026-12-23, `faster-drive-uploads.md`) and the desktop cull app (moved to Drive 2026-12-16).

## Why

Today every original goes browser → R2 staging → Oracle → studio's Drive. Forwarding to Drive is
~75 GB out of Oracle per wedding: 12.5 TB a month at 50 studios (37.5 TB in peak season), which uses
up Oracle's free 10 TB and costs ₹11k–75k a month at $0.025/GB. Shares already upload originals
straight to Drive (`google_drive.start_upload(origin=...)`), so the path exists.

After the change, originals never leave Oracle, Oracle outbound stays inside the free 10 TB up to
50 studios, and no extra server is needed.

## Options compared (priority: performance, safety, reliability; then cost)

| Option | Performance | Safety | Reliability | ₹/month at 50 studios |
|---|---|---|---|---|
| A. Today: browser → R2 → Oracle → Drive | Good | Good (originals sit on R2 for hours) | Very good (R2 buffers every Drive problem) | 11k–75k egress |
| B. Browser → Drive only | Best (Drive and gallery get photos as each finishes) | Best (originals never touch our servers) | Good (no buffer when Drive fails) | ~0 |
| C. R2 → Google Cloud VM → Drive | Good | Good | Very good | ~1,650 + R2 staging |
| D. **Hybrid: B first, A as the fallback buffer** | Best | Best for ~95% of photos | **Best** (Drive problems fall back to R2) | ~0 (fallback traffic fits in the free 10 TB) |
| E. Browser uploads to both R2 and Drive | Poor (studio uploads everything twice) | Good | Very good | ~0 |
| F. R2 → Cloudflare Worker → Drive | Good | Good | Very good | ~$5 Workers plan; conflicts with ADR 0007 (no logic at the edge) |
| G. Windows desktop app uploads to Drive in the background | Best (no browser tab, survives restarts) | Best | Best | ~0; needs the desktop app (approved, later) |

**Chosen (owner, 2026-12-15): B, straight to Drive only, no R2 fallback; G later.** Reliability comes
from the uploader itself: resumable sessions saved in the browser, automatic switching between the
studio's connected Drives (full, revoked, daily limit, mid-file), and a clear pause with an alert only
when every Drive is unusable; the saved sessions carry on when a Drive is fixed. R2 staging and
`forward_to_drive` are removed for bookings and shares. The desktop app later reuses the same uploader
without needing a tab.

Server single point of failure, at ₹0: Oracle Always Free allows the 4 OCPU / 24 GB to be split across
two VMs. Run the main server at 3 OCPU / 18 GB and a standby at 1 OCPU / 6 GB in another fault domain
with a Postgres streaming replica; the Cloudflare tunnel runs on both, so the standby takes traffic if
the main one stops. Nightly dumps to R2 stay as the last line.

## Rules that do not change

- Faces are detected on the **original** only, never on the 2048 px copy.
- Originals live in the studio's Drive (`drive.file` scope); web copies on R2; watermarks on the fly.
- Biometric rules (consent, selfie deletion, faceprints deleted on expiry) are untouched.

## The plan

1. **Resumable upload to Drive.** Keep the booking upload manager (queue, IndexedDB progress, saved
   file handles in Chrome/Edge). Each original goes to a Drive resumable session in chunks (multiples
   of 256 KiB). After a drop or reload the browser asks Google how much arrived
   (`Content-Range: bytes */size`) and sends the rest. The session URL is saved with the progress; it
   can only write that one file, only from our origin, and expires after about a week. The browser
   never gets a Drive token.
2. **Works minimised or in another tab.** The queue already runs at app level. Thumbnail and 2048 px
   copies are made in a Web Worker (OffscreenCanvas, EXIF orientation, sRGB) so a hidden tab is not
   slowed. Closing the browser stops uploading, as today.
3. **Faces on the original.** After a photo reaches Drive, a job reads the original back from Drive
   (inbound to Oracle is free), detects faces and
   discards the bytes. If the browser couldn't make the web copies (old PC out of memory), the same
   job makes them from the original. Only for weddings that use faces
   (Find Me on, or a face-only gallery); turning Find Me on later queues the same job.
4. **Checks without holding the file.** The browser computes an MD5 while uploading. On complete, the
   server reads Drive's `size`, `mimeType`, `md5Checksum` and `imageMediaMetadata`; a mismatch marks the
   photo failed and uploads it again. "Safe to clear the card" shows only after this passes. RAW files:
   the server reads them from Drive and makes the web copies.
5. **Drive full / daily limit / no Drive.** See the switching rules below. No Drive connected: upload
   asks the studio to connect one first.
6. **Removed.** R2 staging of originals, `forward_to_drive` and staging cleanup (photos already staged
   when this ships are forwarded once, then the code goes). Shares move onto the same resumable
   uploader (today they send each file in one piece and cannot resume).
7. **Docs and tests.** CLAUDE.md upload rule, STORAGE_DESIGN.md, ADR. Backend tests for sessions, the
   complete check, switching, face read-back; frontend unit tests for resume against Drive.

## Reliability fixes (added 2026-12-15)

1. **Revoked Drive switches to the next one.** On `DriveAuthError` when opening a session or mid-upload:
   mark the connection `error`, alert the owner once (in-app + email, as today), and open the session on
   the next active Drive in the studio's order. Today shares stop instead.
2. **Daily 750 GB limit switches account.** The limit is per Google account, so on
   `uploadLimitExceeded` / `dailyLimitExceeded` the upload moves to the next connected Drive the same
   day. Only when every Drive is at its limit does it pause with "continues tomorrow" and a
   high-priority alert; the saved sessions resume the next day.
3. **Drive fills up mid-file.** On `storageQuotaExceeded` during a chunk: mark the Drive full, open a
   new session on the next Drive and restart that file from byte 0 there (Google discards the partial
   session). Other files in flight do the same. Respects the studio's spillover setting; without
   spillover it stops and alerts.
4. **No duplicates when browser progress is lost.** Before opening a session the server checks the
   folder for a READY photo with the same name and size (as shares do) and answers "already there";
   with saved progress the browser first re-asks the old session, which returns the finished file.
   Photo rows stuck in UPLOADING past the session lifetime are cleaned up nightly.
5. **Face scan survives a disconnected Drive.** If reading the original fails (revoked, removed,
   transient), the job retries with backoff for up to 7 days, marks the photo `faces_status=waiting`, and
   alerts the studio once ("Reconnect Drive so Find Me can scan N photos"). Reconnecting requeues them.

## Performance and cost optimisations (added 2026-12-15)

Upload (studio's line is the limit; aim to keep it full):
- **3–4 files in parallel**, chunks of 16 MB (32 MB on fast lines, 8 MB after an error), so per-chunk
  round trips are a small share of the time. Measured in the live test before fixing the numbers.
- **Web copies made while the original uploads**, in a Worker pool of 1–2 (by `deviceMemory`), large
  images decoded at reduced size (`createImageBitmap` with `resizeWidth`) to save memory on old PCs.
- **MD5 computed in the same Worker pass** that reads the file for the copies, so the file is read once.
  Needs a small hashing library (Web Crypto has no MD5; e.g. `hash-wasm`, MIT): a new dependency to
  confirm.
- **Copies as WebP** at the current sizes (400 px thumb, 2048 px display); copies upload to R2 only
  after the original is safe in Drive, so a failed original never leaves orphan copies.

Drive:
- **Spread weddings across connected Drives** by most free space, so the 750 GB/day limit and storage
  fill evenly instead of one account hitting both.
- **Cache folder ids** per wedding/function (already done for forwarding) and request only the
  `fields` needed, so a 3,000-photo wedding costs ~3,000 session calls and ~3,000 metadata reads.

Face scan (the only heavy server work left):
- **Adaptive tiling** (built, uncommitted): 4.3× faster than always tiling, same AP.
- **Decode at work size**: Pillow `draft()` lets libjpeg decode a 24 MP JPEG straight to half or quarter
  size; the detector already works below full size, so this cuts decode time and memory with the same
  input to the detector. Tiles that need full detail decode those regions at full size. Verified
  against the benchmark before switching on.
- **Run scans as a low-priority worker** (`nice`, Procrastinate concurrency 2–3) so the API and image
  serving stay fast while scans run; scans of a wedding are batched and run in quiet hours when the
  queue is long.
- **Read-back paced per studio** with backoff, so Drive read limits are never hit.

Serving and storage:
- **Cloudflare caches every image URL** (same signed URL per photo/size/watermark per day, already
  built); turn on the free Tiered Cache so fewer requests reach the server.
- **Guest and Find Me downloads are zipped in the browser** from cached copies (no server work).
- **Trim rule** (built): family-only galleries drop unpicked 2048 px copies 14 days after submission.
- **Expired galleries** delete their web copies; originals stay in Drive.

Infra (cheapest that stays fast):
- One Oracle Always Free ARM server (4 OCPU, 24 GB), account upgraded to pay-as-you-go so it is never
  reclaimed (still ₹0), with a ₹1 budget alert.
- R2 for web copies and nightly database dumps; Cloudflare free plan; free uptime monitor.
- SMS off, WhatsApp via the studio's own phone, email on the free tier until volume needs more.
- An optional second server in peak season only if the Find Me queue runs past a day.

Expected cost (₹/month after year 1): ~100 (1 studio), ~260 (5), ~1,100–3,000 (25), ~3,900–5,200
(50). Almost all of it is R2 storage of web copies, email past the free tier and the domain.

## Before building: live test on a test Google account

Script ready (scratchpad `drive_spike.py`, synthetic files only, binned after). It must show:

- CORS preflight allows `PUT` with `Content-Range` from our origin, and the `Range` header of a 308
  is readable by the browser (`Access-Control-Expose-Headers`).
- Resume after an interruption continues from Google's offset; asking a finished session again
  returns the same file id.
- `md5Checksum` and `imageMediaMetadata` come back and match.
- Upload throughput with 1 vs 3 files in parallel; read-back throughput for face scans.

Blocked until a test account is reconnected (Settings → Google Drive); the stored dev tokens return
`invalid_grant`.

## Remaining weak points (accepted)

- One Oracle server with no standby (same as today): nightly backups, a written restore, uptime alert.
- Web copies depend on the studio's PC speed; RAW copies stay on the server.
- A bad file is noticed after it reaches the studio's Drive, then binned.

## Live test results (2026-12-15, two spare Google accounts, synthetic files only, all deleted after)

| Check | Result |
|---|---|
| Browser may upload straight to Drive (CORS preflight from `http://localhost:3000`) | Pass: origin allowed on the session, the 308 and the final reply |
| Resume after an interruption (status query `bytes */size`) | Pass: 308 with `Range`, upload continued from the right byte, on both Drives |
| `Range` header readable by the browser | Pass (`Access-Control-Expose-Headers` includes `Range`) |
| Re-sending a finished upload | Pass: returns the same file, no duplicate |
| MD5 and size match | Pass on JPEG and binary files |
| Image details from Drive | Pass: 6000 × 4000 read back from `imageMediaMetadata` |
| Speed, one file / three side by side | ~25–33 Mbit/s / ~32–33 Mbit/s: the test line's limit, so parallel uploads mainly help on faster lines |
| Read-back for the face scan | Pass, identical bytes, ~30–35 Mbit/s; one read failed once with a network error and passed on retry (the job's retry covers it) |
| A file bigger than the Drive's free space | Google refuses it **when the upload is opened** (403 `storageQuotaExceeded`), before any bytes are sent; the same file then uploaded fully (1.33 GB, 290 s) to the next Drive. A Drive filling mid-file can only happen when several uploads compete, which fix 3 covers |
| Clean-up | Test folders permanently deleted; both Drives back to their starting free space |

Bugs found and fixed in the same pass: a Google sign-in without the Drive box ticked was saved and shown as
"Connected" (now refused with a clear message), and a revoked login kept showing "Connected" (the Drive page
now checks with Google, marks it broken and alerts the owner once).
