# Optimisation audit (2026-11-12)

Scope: the paths that carry real load once studios go live: public gallery and image delivery (low-end Android on 4G), upload processing, face detection and matching, database indexes, and the frontend bundles of the public pages.

Method:
- read the hot-path code;
- queried the local database (port 5433) for foreign keys without an index;
- measured the JS each route ships, using the existing production build (`.next`, built 2026-11-12 16:42).

Nothing has been changed yet; this is a findings list. Studio-only screens (billing, bookings) were skimmed, not profiled. They are low-volume and not the bottleneck.

> **Update, same day:** the working tree has since changed `images.py`. Image links now end in `.webp`, so Cloudflare caches them by default, and a 1280 px "screen" copy is served through `srcset`. Items 1 and 12 look addressed in code. Verify `cf-cache-status: HIT` after deploy. Re-check the other items against the current code before fixing them.

**Already good (keep):**
- Face search uses a per-event in-memory index with a DB-stamp check and an LRU of 16 events.
- kNN people grouping works in blocks, so memory stays flat at 20k faces.
- Pillow and ONNX work in the API runs off the event loop.
- Public routers have in-memory rate ceilings.
- ZIPs are built by a job and downloaded straight from R2.
- Upload and AI work are on separate job queues.
- MediaPipe is lazy-imported.
- Thumbnails in the grid use `loading="lazy"`.
- Indexes exist on the main read paths: photos by folder and position, faces by order and model, picks by selector and photo, gallery views.

---

## Priority 1: cost and latency at launch

### 1. Gallery images are probably not cached by Cloudflare: every view hits AWS
`/api/v1/img/{token}` sends `Cache-Control: public, max-age=86400, immutable` (`backend/app/features/gallery/images.py:113`). But Cloudflare only caches **file extensions on its default list**, and this path has none. Without a **Cache Rule** ("Eligible for cache" on `/api/v1/img/*`), every thumbnail and display image goes:

Cloudflare → tunnel → **Next.js rewrite proxy** → FastAPI → R2

…and back out through AWS. Nothing in `docs/DEPLOYMENT.md` sets that rule. Cost: AWS egress on every image (against the "heavy bytes never go through AWS egress" rule), plus Pillow work on every view of a watermarked gallery. A 300-photo gallery opened by 200 guests is about 60k origin hits instead of about 300.

**Fix:**
1. Add a Cloudflare Cache Rule for `/api/v1/img/*` (respect origin TTL, ignore cookies, cache key = full path) and document it in DEPLOYMENT.md.
2. Check it after deploy: `cf-cache-status: HIT` on the second request.

### 2. Image bytes are proxied through the Next.js server
`frontend/next.config.ts:20` rewrites `/api/*` to the API, and `api_public_url` defaults to the web origin. So every image, original download and ZIP-less file passes through Node as well as FastAPI: double buffering, extra latency and extra CPU on the one beta box.

**Fix:** a cloudflared ingress rule that sends `/api/*` (at least `/api/v1/img/*`) straight to `api:8000`, keeping the same origin so cookies and CSRF still work.

### 3. Original downloads load the whole file into API memory
`gallery/public.py:503-516` reads the full original (staging object, or Drive via `download_original`) into memory and returns it from the API. A 25–50 MB JPEG/RAW × a few family members at once means hundreds of MB of RAM on a small instance, and the bytes leave through AWS.

**Fix:**
- **Staging:** return a presigned R2 URL with `Content-Disposition`.
- **Drive:** stream (`StreamingResponse` with chunked Drive reads), or better, copy the original to a short-lived R2 object in a job and hand out a presigned link (the same pattern as ZIPs).

### 4. Upload processing blocks the worker's event loop
`media/processing.py:62` calls `render_copies` (Pillow decode of a 24 MP JPEG, two LANCZOS resizes, two WebP encodes, about 1–3 s) **directly in the async job**. The `worker` container runs `default,media,notifications` with `--concurrency=3` on one event loop. So during an upload burst, photos process one at a time, and WhatsApp, email and Drive jobs stall behind them.

**Fix:**
- `await asyncio.to_thread(render_copies, data)`.
- Inside it, call `source.draft("RGB", (DISPLAY_EDGE, DISPLAY_EDGE))` before decoding JPEGs. libjpeg then decodes at ½ or ¼ scale, which is about 3–4× faster with much less memory.
- Make the thumbnail from the 2048 copy, not from the full image again.

Expected: about 3–5× faster per photo, and real concurrency.

### 5. Long transactions hold DB connections and row locks during slow I/O
`process_photo` (`processing.py:56`) and `detect_photo` (`faces/service.py:75`) `SELECT … FOR UPDATE` the photo, then download 10–50 MB (R2 or Drive), decode and run inference **inside that transaction**. Each job holds a pooled connection (the AI worker pool is 3) and the row lock for seconds; Drive retries can stretch that to minutes.

**Fix:** claim the row with a short transaction (set a `processing` status and commit), do the I/O and compute outside any transaction, then write results in a second short transaction.

---

## Priority 2: database scaling (cheap to fix now, painful later)

### 6. Missing indexes on foreign keys used by deletes and joins
Unindexed FKs found in the local DB. These matter because the tables grow per photo or per face:

| FK | Why it hurts |
|---|---|
| `faces.person_id → people` (SET NULL) | `recluster` deletes every `Person` of an event. Postgres must find referencing faces **for each deleted person** with no index, which means a full scan of `faces` (all events) per person. 2,000 people × a multi-million-row table makes regrouping effectively hang. It is also used by `photos(person=…)`. **Highest priority.** |
| `guest_matches.face_id → faces` (SET NULL) | Re-running detection deletes a photo's faces, and each one scans `guest_matches`. |
| `guest_matches.photo_id → photos` (CASCADE) | Photo deletes and post-selection "Remove" cleanup scan `guest_matches`. |
| `people.cover_face_id → faces` (SET NULL) | Each face delete scans `people`. |
| `faces.studio_id`, `galleries.studio_id`, `photo_folders.studio_id` (CASCADE) | Studio deletion scans these big tables (rare but huge). |
| `quotations.order_id` | Read by booking pages (one quotation per booking). |
| `photo_folders.function_id`, `photo_folders.cover_photo_id`, `galleries.cover_photo_id` | Small tables; low priority. |

**Fix:** one Alembic migration adding these indexes (`CREATE INDEX CONCURRENTLY` in production). The FKs on `created_by`/`uploaded_by`/`accepted_by` columns can stay unindexed: users are rarely deleted.

### 7. Every public gallery request makes 3–4 DB round trips, one on a separate connection
`gallery/public.py:70` `load()` runs on every gallery call (meta, each photo page, each pick, each download):
- `rate_limit.guard_lookups` (a **second pooled connection**, `core/rate_limit.py:85`);
- gallery by code;
- studio;
- selector.

On the pick-heavy selection screen, `set_pick` adds two `count(*)` calls on picks. Fine at beta scale, but it doubles the connections used per request.

**Fix:**
- Only call `guard_lookups` when the code is **not** found, or keep the per-IP miss count in process memory, like `ceiling_by_ip`.
- Join studio and gallery in one query.
- Reuse the first `_picked` count, adjusted by the change, instead of counting again.

### 8. Photo pages re-count the folder on every page
`photos()` (`public.py:340`) runs `count(*)` over the filtered subquery for every infinite-scroll page, then `OFFSET`. With 3–5k photos per folder, deep offsets and repeated counts add up on phones scrolling fast.

**Fix:**
- Return `total` only for `offset == 0`; the client keeps it.
- Later, move to keyset pagination on `(position, created_at, id)`.

---

## Priority 3: frontend weight on the 4G pages

Measured from the current build (client chunks per route, gzip):

| Route | JS (gzip) |
|---|---|
| `/g/[code]` public gallery | **215 KB** |
| `/guest/[code]` guest selfie | **181 KB** |
| studio dashboard | 97 KB |

The public pages ship about 2× the studio dashboard, even though CLAUDE.md says they "must work on low-end Android over 4G".

### 9. The public gallery imports the whole studio gallery panel
`features/gallery/client/gallery-app.tsx:42` imports `FaceCrop` from `../studio-gallery-panel`. That module pulls in the studio-only date-time picker, phone input, flow steps, stats, `useCan`/me-context and selection-panel into the public bundle.

**Fix:** move `FaceCrop` (25 lines, no dependencies) to `features/gallery/client/shared.tsx` or `components/shared/face-crop.tsx`.

### 10. Zod (≈44 KB gz) and react-day-picker (≈26 KB gz) load up front
`gallery/client/shared.tsx` uses `zod` + `react-hook-form` + `DatePicker` for the access form (album ID + date) and the Enquire dialog. The date picker is only needed in album-ID mode, and Enquire only when tapped.

**Fix:**
- `next/dynamic` the Enquire dialog and the album-ID form.
- For these two tiny forms, use `zod/mini` or plain checks.

Expected: about 70–90 KB gzip off `/g/[code]`, roughly 35–40% of its JS.

### 11. Guest liveness model comes from Google's CDN
`features/guest/liveness.ts:12` fetches the `face_landmarker.task` model (several MB) from `storage.googleapis.com` on every guest's phone. This is a third-party request on the biometric screen, and Google's cache headers are outside our control.

**Fix:** self-host the model next to the self-hosted WASM, serve it with long cache headers through Cloudflare, and preload it while the consent screen is shown.

### 12. Images: no responsive sizes in the lightbox
The grid uses 400 px thumbnails (good). The lightbox always loads the 2048 px copy, about 300–600 KB WebP, even on a 360 px-wide phone.

**Fix (no schema change):** add a third ~1080 px "phone" copy in `render_copies` and use `srcset`/`sizes` in the lightbox. Defer this until item 1 is in place, so each extra size is cached at the edge.

---

## Priority 4: face pipeline efficiency

### 13. Each original is downloaded three times
`process_photo`, `detect_photo` and `forward_to_drive` each `storage.get()` the same 10–50 MB staging object. R2 egress is free, but this costs worker time and memory per photo.

**Fix:** run face detection inside the processing job when AI is on (one download, one decode). Or at least decode for faces using the `draft` trick at a fixed long edge (e.g. 4096 px). That still keeps back-row faces at about 25 px or more, and is about 2× faster than decoding the full 24 MP.

### 14. Group boost recomputes every centroid on every search
`face_scores` (`faces/service.py:244-254`) loops over every person group and recomputes its centroid for each guest search. That is O(groups × faces) per selfie: about 40M boolean ops at 20k faces and 2k groups.

**Fix:** compute the centroid matrix once in `event_index` (the stamp already covers `person_id` changes). The boost then becomes one `(G×D)·(D×Q)` matmul plus a gather.

---

## Suggested order

| # | Item | Effort | Win |
|---|---|---|---|
| 1 | Cloudflare cache rule for `/api/v1/img/*` + document + verify | 30 min (dashboard) | Largest cost and latency win |
| 2 | Migration: indexes from item 6 | 1 h | Prevents a regrouping meltdown at scale |
| 3 | `to_thread` + JPEG `draft` in `render_copies` | 1 h | 3–5× upload throughput; jobs stop stalling |
| 4 | Move `FaceCrop`, lazy-load Enquire and album-ID form | 1–2 h | −70–90 KB on the 4G gallery |
| 5 | Presign or stream original downloads | 2 h | Protects RAM and AWS egress |
| 6 | Short transactions in media/faces jobs | 2–3 h | Frees pool connections and locks |
| 7 | Tunnel route `/api` → `api:8000` | 30 min | Removes the Node proxy hop |
| 8 | Self-host liveness model | 30 min | Faster guest flow; no third-party call |
| 9 | `load()` round trips, count on first page only | 2 h | Fewer DB connections per gallery request |
| 10 | Centroid cache, single download per photo, phone-size copy | 0.5–1 day | Smoother AI at large events |

Items 1, 2, 3 and 4 give most of the benefit and are each small.
