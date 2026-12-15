# Cull revamp: current vs proposed flow (2026-12-15, approved with changes)

## What "Cull" is today

| Surface | Where | What it does |
|---|---|---|
| Slate Cull desktop app | `desktop-cull/` (Python server + vanilla `ui/app.js`, 2,600 lines) | Import card, tethered shooting, analyse, Final Selection, Smart review, Coverage, Storyboard, People/VIP, Chapters, Cameras, AI Edit, AI Retouch, Battle Mode, swipe mode, export (XMP/JPEG/TIFF/PNG/WebP), send to gallery, fetch submitted album picks, 12×8 proofs, catalog backup/restore/relink, update channel |
| Desktop → web API | `backend/app/features/media/cull_router.py` (`/api/v1/cull/*`) | Connection code, booking search, private ("Slate Cull · …", hidden) upload folders, resumable uploads, storage report, shot checklist sync, delivery status, submitted album picks |
| Web, booking **Photos** tab | `features/media/photos-panel.tsx` | "Copy Slate Cull connection code", "Copy booking link for Slate Cull", folder visibility toggle, shot checklist |
| Web, booking **Album selection** tab | `features/gallery/booking-gallery-tabs.tsx`, `selection-panel.tsx` | PIN, share, selector links (WhatsApp), picks summary, Copy to Drive, "Copy picked filenames", "Download picks for Slate Cull" (JSON) |
| Web, couple checklist | `app/photo-checklist/page.tsx` | Couple reviews the must-have shot list |

There is no cull page in the web app; culling happens only in the desktop app.

## Current flow (11 steps across two apps)

1. Desktop: Open event or Import card → set photo limit → Analyse.
2. Desktop: review Final Selection, plus Smart review, Coverage, Storyboard, Battle Mode, swipe mode (several overlapping ways to do the same job).
3. Desktop: Export final selection (a dialog with 6 formats, looks, crop, retouch presets).
4. Web: Booking → **Photos** → Copy Slate Cull connection code.
5. Desktop: paste code → Connect → search booking → choose between **Export and upload privately** and **Upload N JPEGs privately**.
6. Web: Booking → **Photos** → wait for processing → un-hide each "Slate Cull · Function" folder one by one.
7. Web: Booking → **Album selection** → set PIN → Share the gallery.
8. Web: send the couple's selection link on WhatsApp.
9. Couple picks and submits.
10. Web: Download picks for Slate Cull (JSON) **or** Desktop: Submitted album picks (API): two ways to do the same thing.
11. Desktop: copy matched originals (+ optional 12×8 proofs).

Pain points: the studio switches apps three times; the culled photos stay invisible to the couple until folders are un-hidden by hand on a different tab; two upload buttons, two booking-link methods and two picks-return methods; the desktop app carries editing/retouch tools that are out of scope (CLAUDE.md, 2026-12-08: "no tethering SDKs, retouch, album design").

## Proposed flow (4 stages, one primary action each)

```
Import ──► Cull ──► Send to album selection ──► Get the couple's picks back
(desktop)  (desktop)  (desktop → web, one click)   (desktop, one click)
```

1. **Import**: Open event folder or Import card (verified copy + backup). Unchanged engine.
2. **Cull**: Analyse → **Final Selection** is the one review surface. Smart review becomes a filter inside it ("Needs a look"); Compare (renamed from Battle Mode) stays for bursts. Keyboard flow (P / X / 1–5 / C) unchanged.
3. **Send to album selection** (replaces "Export final selection" + "Send to the client gallery"):
   - Connect once (connection code, remembered); the event's linked booking is pre-chosen.
   - One button: **Send N picks to album selection**. It renders gallery JPEGs by function and uploads them privately (as today).
   - When the upload finishes, the desktop opens `…/bookings/{id}?tab=selection&from=cull` in the browser.
4. **Web, Album selection tab** gets a **"Culled photos from Slate Cull"** step at the top (the tab's `NextStep`):
   - "312 culled photos arrived in 4 function folders. Add them to album selection." One button makes those private Slate Cull folders visible (new endpoint `POST /api/v1/galleries/orders/{order_id}/cull-folders/publish`, audited).
   - The next step then becomes the existing PIN → Share → **Send to the couple on WhatsApp**. So: culled picks → selection link sent, on one tab, in three clicks.
5. **Get picks back**: desktop **Fetch the couple's picks** (existing `/cull/bookings/{id}/album`) copies the matched originals into the event folder and lists missing ones. The web keeps Copy to Drive (couple originals via Drive, per the 2026-12-14 download rules).

Export to Lightroom/XMP stays as a secondary action ("Export for editing") because photographers edit in Lightroom after the cull.

## Remove or hide

**Owner decision (2026-12-15):** keep AI Retouch and AI Edit (R1, R2) and all exports (R4); remove album
design (R3); apply R5–R14. R13 removes "What's new" and the "Learn my taste" button (taste now learns
when automatic picks are rebuilt); R14 moves Restore catalog to the home screen under Recent events.
Tethered shooting (R5) moved under Import card → Advanced; the header shows it only while a watch runs.


| # | Feature | Where | Proposal | Reason |
|---|---|---|---|---|
| R1 (kept) | AI Retouch (skin smoothing, blemish healing, backgrounds, cutouts, portrait presets) | desktop | **Remove from UI** (code dormant one release, then delete) | Out of scope per CLAUDE.md 2026-12-08 ("no … retouch"); biggest source of clutter |
| R2 (kept) | AI Edit (looks, learned style, crop, "Download edited copy") | desktop | **Remove from UI** | Editing happens in Lightroom; overlaps R1; confuses "cull" with "edit" |
| R3 | 12×8 album proofs (one/two photos per page) | desktop | **Remove** | Album design is out of scope |
| R4 (kept) | Rendered TIFF / PNG / WebP exports, looks and crop in export | desktop | **Remove**; keep originals + XMP and gallery JPEGs | Only needed for R1/R2 output |
| R5 | Tethered shooting (folder watch) | desktop | **Hide** behind Settings → Advanced | Rarely used on a wedding day; adds a top-bar button |
| R6 | Storyboard / Wedding story workspace | desktop | **Remove** | Duplicates Final Selection's coverage picks |
| R7 | Swipe mode (Keep / Skip / Reject buttons) | desktop | **Remove** | Duplicates P / X keys and Compare |
| R8 | Two upload buttons ("Export and upload privately", "Upload N JPEGs privately") | desktop | **Merge** into one "Send to album selection" | Same result, two choices |
| R9 | Manual handoff (paste booking Photos link) | desktop | **Remove** | Replaced by the connection; a second way to link |
| R10 | "Copy booking link for Slate Cull" | web Photos tab | **Remove** | Only fed R9 |
| R11 | "Download picks for Slate Cull" (JSON) and "Copy picked filenames" | web Album selection | **Remove** | Desktop fetches picks over the API |
| R12 | Connection code button on Photos tab | web | **Move** to the Album selection tab's Cull card | The hand-off lives where the result is used |
| R13 | "What's new" on desktop home, "Learn my taste" button | desktop | **Remove** (taste still learns automatically from picks) | Noise; learning is already automatic |
| R14 | Restore catalog in the top bar | desktop | **Move** to Project overview | Rare recovery action in prime space |

Kept: Import card, Analyse with photo limit, Final Selection, Needs-a-look filters, Compare, People/VIP, Coverage + must-have shots (synced with the booking checklist), multi-camera sync, XMP export, catalog backup/relink/offline, update channel.

## UI approach (inside the design rules)

- **Web**: no new component library. Reuse `NextStep`, `Panel`, `Stat`, `LinkCard` and the shadcn/Base UI components already in the repo. No ADR needed.
- **Desktop UI** is plain HTML/CSS/JS served on 127.0.0.1, so React component libraries don't apply. Its `app.css` still uses the pre-2026-12-08 palette (`#f7f4ee`, flat oxblood buttons, no rani/peacock). Bring it onto the current tokens (paper `#fcf9f9`, CTA gradient, sidebar gradient, `shadow-card`, tone tiles, rani progress), using `ui-ux-pro-max` and `unslop` for layout and polish only. A **stage bar** (Import · Cull · Send · Picks back) replaces the crowded top bar.
- Skills: `ui-ux-pro-max`, `unslop`, `studio-slate-design`, `frontend-design`, `ecc:frontend-patterns`, `ecc:react-patterns`, `ecc:fastapi-patterns`.

## Follow-ups (not in this change)

- The Cull desktop CI builds macOS artifacts though Mac is out of scope; drop those jobs separately.
- Delete the dormant AI Edit/Retouch Python modules (`develop.py`, `portrait.py`) after one release.
