# ADR 0017 — Photo shares: photos that don't belong to a booking

**Status:** Accepted (2026-12-06, owner request: "only selected photos upload and a shareable link is
created", with an in-app folder browser, kept separate from album selection; started from a booking or
standalone; view and download only).

## Context
Until now every photo and folder belonged to a booking (`order_id NOT NULL`), went through the full upload
pipeline (web copies, face AI, forward to the studio's Drive) and appeared in the album and selection. Studios
also want to send a handful of photos quickly (a teaser, a few portraits, a reel's stills) without building a
gallery, sometimes for work that has no booking at all.

## Decision
- A new `shares` table (title, message, unguessable `code`, optional PIN hash, `expires_at`, `purged_at`,
  optional `order_id`). Photos and folders belong to **either** a booking or a share: `share_id` is added,
  `order_id` becomes nullable, and a check constraint enforces exactly one of the two.
- The studio picks photos in **Studio Slate's own folder browser** (File System Access API, with a
  `webkitdirectory` fallback). Previews are made in the browser; nothing uploads until the studio ticks
  photos and confirms. Recent folder handles stay in IndexedDB on that computer only.
- **Originals go straight from the browser to the studio's Google Drive; web copies go to R2.** (Owner
  decision 2026-12-06: "Drive always, R2 web copies, no original reaches R2".) A connected Drive is
  required to make a share (`drive_not_connected`). Share photos don't use the booking upload pipeline
  (`POST /media/.../uploads` refuses share folders); instead:
  1. The browser makes the 2048 px display and 400 px thumbnail WebP copies itself (canvas, EXIF
     orientation applied). Browsers that can't write WebP (Safari) get a clear message. JPEG, PNG and WebP
     only; HEIC and RAW are refused.
  2. `POST /shares/{id}/uploads` creates the photo rows and, per photo, opens a **Drive resumable upload
     session** into `<root>/Shares/<share title>/` (folders created with `drive.file`), started by the
     server with the app's `Origin` header so the browser may PUT to it, plus two presigned R2 PUTs for the
     web copies.
  3. The browser PUTs the original to Google and the two copies to R2.
  4. `POST /shares/{id}/photos/{photo_id}/complete` checks both web copies are real WebP within size
     limits and that the Drive file sits in the share's folder with the declared size, then marks the
     photo ready. No face AI.
- Shares use the studio's Drives in its arranged order (active first). A Drive known to be full is skipped;
  when Google refuses a session with "storage full", the share moves to the next Drive with room (if the
  studio allows hand-over), remembers it on the share's folder and alerts the studio. Completion checks the
  Drive the photo was actually sent to.
- A Drive whose access is revoked raises one alert to reconnect it; its originals move on to the next
  usable Drive in the studio's order, and stay staged as "not connected" only when no other Drive is usable
  (owner decision 2026-12-06; replaces the earlier "always stay staged" rule).
- The original never touches R2 or our servers, so it costs us no storage or egress. The upload session URL
  is a short-lived capability for one file in the studio's Drive; it is sent only to the signed-in studio.
- **Unverified until tested against real Google:** that Google answers the browser's CORS PUT to a session
  the server started with an `Origin` header (documented behaviour, but not exercised by the test suite,
  which mocks Drive).
- The public page `/share/{code}` shows the photos to view and download (the 2048 px web copy). No
  choosing, no comments. A PIN is optional, checked server-side, and rate limited per share and per IP;
  code lookups are rate limited like other public codes.
- Expiry is required (at most 366 days). An hourly job deletes the web copies (never the Drive originals) and photo rows of expired
  shares; deleting a share does it at once.
- A booking's shares show on its Photos tab but never appear in its album, selection, face search or Drive
  export.

## Consequences
- Every query that assumed `photos.order_id` is set now handles `None` (Drive, next steps, drive space).
- Cost stays low: we store only web-size copies, and only until the link ends. Originals stay in the
  studio's Drive after the link ends or the share is deleted; the share page links to that folder.
- Studio upload bandwidth is spent once per original (to Google), plus the small web copies.
- A share can't later be "promoted" into a booking's album; the studio uploads to the booking instead.
