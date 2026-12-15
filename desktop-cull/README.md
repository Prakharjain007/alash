# Studio Slate Cull

Offline culling for wedding and event photographers. Open the day's folder (JPEG, RAW or both) and
it suggests the best frame of every burst, flags soft focus, closed eyes, mid-speech frames,
duplicates and exposure problems, lines up every camera's clock, groups people, and exports the
keepers with XMP sidecars for Lightroom, Capture One or Photo Mechanic. Culling and editing run
locally. The desktop app reads source photos and uploads gallery JPEG copies when you choose to send them.

## Run

Python 3.12. From this folder:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m cull.release_check --fetch-sface
.venv/Scripts/python.exe run.py            # or: run.py "D:\Weddings\Priya and Arjun"
```

On macOS use `.venv/bin/python` for the same commands. The review app opens in your browser at a private `127.0.0.1` address. Analyse an event without the
app: `.venv/Scripts/python.exe -m cull.pipeline <folder> [conservative|balanced|aggressive]`.

## Enhanced local models

Run `tools/export_models.py` once from a separate model export environment. Then launch
`.venv/Scripts/python.exe run.py --engine hybrid` on Windows or
`.venv/bin/python run.py --engine hybrid` on macOS. Hybrid uses DINOv2 Small for matching moments and
SigLIP 2 Base for scene names and additional quality cues. YuNet, MediaPipe, and SFace continue to
handle focused face tasks. The model export downloads public weights. Inference runs offline.

To compare the studio's Indian-wedding fine-tune for People matching, place the approved local
checkpoint at `models/auraface_ft.onnx` and launch `run.py --engine hybrid --face-model auraface`.
Its People data is kept in a separate catalog. The standard package excludes this studio checkpoint.
`package_app.py --include-enhanced` bundles the public DINOv2 and SigLIP 2 assets.

The desktop launcher defaults to Hybrid when the local DINOv2 and SigLIP 2 files are present. Use `--engine classic` for lower memory machines. Review data lives in a separate catalog for each
engine. Existing enhanced catalogs reanalyse once to regenerate descriptors and face embeddings.
Photo picks and ratings stay in the catalog. Review People labels and VIPs after reanalysis.

## What it does

Set an upper limit when opening an event. After analysis, suggested keepers appear in **Final
Selection** up to that limit. Review the other categories in their own tabs. A category action
changes that view only. **All Photos** always lists the source photos. Export uses the final list.

- **Import card**: copies a card into the event (and a backup drive at the same time), checks every copy by checksum, resumes after an interruption; the card is never changed.
- **Tethered shooting** (Import card → Advanced): watches the folder your camera software saves into (EOS Utility, Nikon, Sony Imaging Edge or any other) and imports each finished frame through the same verified copy, backup and manifest as a card import, then scores it. See below.
- **AI select**: per-burst keeper, sensitivity presets, review buckets (AI selected, Needs review, Duplicates, Blurred, Closed eyes, Mid-speech, Exposure, No subject, Framing), eye-first sharpness, compare view with eyes at full size.
- **Subject-aware checks**: sharpness is measured on the faces or the salient subject and compared with the rest of the shoot (same camera, and same chapter once it has 30 or more frames), so a crisp subject on a soft background is kept and a soft subject is flagged as motion blur or out of focus. **No subject** collects blank and accidental frames (lens cap, floor, nothing in focus) while keeping detail shots; **Framing** collects tilted horizons and faces cut by the frame edge. Both are soft categories you can switch off under **Cull criteria**. Older catalogs are measured from their cached previews the next time the event is opened; faces and people names stay.
- **Album picks that cover the event**: automatic Final Selection fills up function by function, chapter by chapter, then the couple, VIPs and recurring people, groups, and a mix of portrait, candid, group, detail and wide shots across the day, while near-duplicates of a photo already chosen lose value. Each automatic pick shows why it was chosen (for example "first from Haldi", "first photo of a VIP", "adds a detail shot"). **Cover every person** and **Mix shot types** switch those goals off; rebuild automatic picks to apply them. Nothing is deleted; every flag only moves a photo between categories.
- **Learns your taste**: your picks and rejects train a small local model that shifts future suggestions; it learns each time you rebuild automatic picks.
- **Multi-camera**: finds each body's clock offset by matching moments; pin it by hand when unsure.
- **People and VIPs**: faces grouped on this computer; VIP photos count for more.
- **Export**: verified copies (RAW + JPEG, RAW only or JPEG only), XMP stars/labels/rejects/keywords, CSV report; undo moves an export to the project bin.
- **Resumable**: results live in `<event>/.studioslate-cull/catalog.db`; a crash or closed lid loses only photos in flight.

Keyboard: arrows, Space (big view), P add to Final, X reject, U clear, 1–5 stars, 6–9 colour, C compare, B next burst, Ctrl+Z undo (returns to the photo it changed), ? help. In compare, P marks frames to keep, Enter saves and opens the next group, N skips it; X, U, stars and colours act on the frame in focus.

## Tethered shooting

Open the event, click **Tethered shooting** and enter the folder the camera software saves into,
an optional backup folder and the folder name inside the event (default `Tethered <date>`). Slate
checks the camera folder every 2 seconds (5 on battery) using only the standard library, so it works the same
on local drives and network shares. A frame is imported when its size and time are unchanged across
two checks, it is at least a second old, and the camera software no longer has it open. Each frame
is copied into the event and the backup, checked by checksum and recorded in both
`import-manifest.json` files. When half of a RAW+JPEG pair is still being written, the
finished half waits, so pairs arrive together. New frames are analysed at most every 10 seconds
(60 on battery, with half the workers). The dialog shows frames captured, imported, backed up and
scored, plus the latest suggestions.

The camera folder is only read, and it must be outside the event and the backup. If the app closes
while watching, the watch resumes from the manifests when you reopen the event. Frames that were
already imported are not copied again. A different file with an imported file's name is reported
and never overwritten, for example after a camera counter reset. Camera SDK tethering (USB or Wi-Fi
control from Slate) is not included; use the camera maker's software to capture.

## Finish an event

After analysis, check **Coverage** and mark important people. Rebuild automatic picks when you
change the event’s priorities. Open **AI Edit** for colour looks, exposure and face-aware crop, or
**AI Retouch** for skin smoothing, spot healing, per-face light, eye brightening and backgrounds.
Both are available from Project overview and the photo viewer. Slate saves each set of adjustments
independently and applies them together to finished photos.

In AI Edit, choose a built-in look, save a named look for the event, or mark an edit as a style
example. Learned style uses nearby lighting and camera examples from that event. Remove an
individual example from the same panel. In AI Retouch, choose a face, then adjust its light or eyes.
Select **Find possible blemishes** and click a numbered marker to heal it. Use the manual healing
brush for other small spots. Choose background blur, a solid colour, a local background image, or a
transparent cutout. Save settings before leaving the photo.

Under **AI Retouch → Skin retouch**, choose **Natural**, **Editorial** or **Soft portrait** for
face-only smoothing. Preview the skin mask, select one face or all detected faces, and tune fine
texture, small variations, broad tone, protection, feathering and opacity. The skin brightness,
warmth and contrast controls use the same mask. The face landmarker protects eyes, brows and lips,
and the skin segmentation model limits the effect to facial skin. Small or uncertain faces are
skipped. **Quick smoothing** keeps the original skin-smoothing workflow. Choose the same portrait
presets in finished export to apply them to the Final Selection. Individual retouch settings take
priority over the batch preset.

The portrait control design draws on Imagenomic’s documentation of detail bands and skin-mask
controls. Slate renders the effect locally using its bundled MediaPipe models and its own filters.
[Imagenomic Portraiture controls](https://imagenomic.com/StaticFiles/Portraiture2PluginUsersGuide.pdf#page=22)

Open **Export & send** (or step 3 in the header) and expand **Export files for editing** to see missing function coverage, unreadable files and pending
analysis before exporting. Choose originals for an XMP handoff or finished JPEG, TIFF, WebP or
PNG copies. Rendered exports offer a maximum long edge and JPEG/WebP quality. PNG, TIFF and
WebP preserve cutout transparency. JPEG and client gallery copies use a white background.
Choose a look and crop in the export dialog and optionally save those settings as event defaults
for future editing and exports. Saved photo adjustments take priority in their respective
workflows. The export job runs in the background while Slate is open. Reopen the export screen
to check progress and file failures. Source files remain untouched.

If a file was unreadable and the event drive is available again, use **Smart review → Retry
unreadable photos**. Use **Project overview → Back up catalog** to save a verified SQLite copy
and optional review previews to another folder. Back up original photos separately.
Choose **Keep available offline** before disconnecting a drive. This switches the active event to
a catalog and previews stored on this computer. Reopen it from Recent events to review and rate
cached photos while the originals are offline. Use **Relink originals** after moving an event or
changing drive letters. Slate checks event-relative paths, sizes and modification times before
changing the link. Use **Restore a catalog backup** under Recent events on the home screen to open a verified backup. Restoring
creates a separate local catalog. Replacing a registration keeps its previous files available.

### Required shots and delivery verification

In **Coverage → Must-have shots**, add a wedding template or enter requirements individually.
Give each one a crew assignment, review deadline and, when applicable, function and named people.
Slate searches the full catalog, including rejects, and offers up to three alternatives. Matching
a function or people produces a suggestion. The exact moment or family combination requires
photographer confirmation. Link a frame from the short list or by its event-relative path.
Unresolved requirements appear in export preflight.

Connect Slate web and pick a booking in **Export & send**. **Load booking checklist** pulls
the studio and couple's changes and **Sync with booking** publishes the desktop list and its
human-confirmed coverage states. The booking's **Photos → Wedding photo checklist** works on a
phone and updates while open. Crew or studio staff with the booking permission can mark capture as
confirmed. Request a separate couple review link in that panel. It exposes only the checklist
titles and functions and replaces the previous link. The desktop previews and source paths
stay local.

**Check client gallery** checks the ready status and current visibility of the uploaded export
attached to a confirmed frame. It distinguishes hidden folders, unpublished or expired
galleries, processing and failures. A published status means the frame is available to the
booking gallery's authorised clients. It does not indicate that the couple opened the photo.
Verified backup evidence comes from matching card or camera import manifests; older or manual
copies may show as unverified. A photo edited again needs a new gallery export.

The header shows where the event stands: **Import → Cull → Send to album selection → Couple’s picks**.
To send, open **Export & send**. In Slate web, open the booking’s **Album selection** tab and copy
the Slate Cull connection code; paste it in Slate Cull, pick the booking and click
**Send N picks to album selection**. Slate groups the JPEGs by recognised function (unclassified
frames go to **Other photos**) and uploads them into private folders, straight to the studio's
Google Drive (16 MB chunks, checked by size and MD5); Slate keeps only the small gallery copies, so
the studio needs a connected Drive. If the connection drops, **Resume sending** continues from saved
progress: Slate Cull asks Google how much arrived and sends only the rest. Back in the booking’s **Album selection** tab,
**Add to album selection** shows the culled photos to the couple once processing is done; then send
the selection link from the same tab. After the couple submits, **Copy the couple’s picks** copies
the matched RAW and JPEG originals into `Album picks` and reports missing ones. Keep them for final
album edits and lab-specific layout.

The Lightroom XMP profile writes saved exposure, contrast, highlights, shadows, saturation and
crop. The Capture One and Photo Mechanic option writes ratings, labels and keywords. Render TIFF,
PNG or JPEG when the destination needs the visible retouch or a faithful copy of the Slate look.

## Tests and speed

### RAW compatibility

Slate discovers Canon CR2/CR3, Nikon NEF/NRW, Sony ARW, Fujifilm RAF, Adobe DNG,
Panasonic RW2, Olympus ORF, Pentax PEF, Samsung SRW, Hasselblad 3FR, and Phase One IIQ.
The exact camera, compression mode and installed LibRaw version determine decoding support.
A RAW can have a readable camera preview while full edited export still needs a compatible decoder.
Before a paid shoot, run `python tools/check_raw.py --render <camera-sample-file>` with a sample
from each camera and recording mode. The tool checks review preview and full RAW decode.
See the [LibRaw camera list](https://www.libraw.org/supported-cameras) for the upstream coverage.

### Large wedding review benchmark

On a Windows laptop with a Ryzen 9 5900HX and 15 GiB usable RAM, a cached catalog of 1,693
wedding photos returned review data in **64.5 ms median** and **191.7 ms at the 95th percentile**
across 40 requests split between All Photos, Final Selection, Needs review, and Duplicates.
This measures the local review API with an already analysed catalog. It excludes image
painting, photographer review time, and a cold analysis of the event.

```powershell
.venv/Scripts/python.exe -m pytest tests -q
.venv/Scripts/python.exe benchmark.py --count 300 --size 6000x4000 --workers 1,4,auto
```

The benchmark prints photos per second, each event-pass stage and the analysis time per photo. The
subject, blur and framing measurements are plain OpenCV/NumPy statistics (spectral-residual saliency,
the Crete-Roffet no-reference blur metric, Hough lines for the horizon); they add no model files, downloads
or licences.

Tests and the benchmark use generated images only. Design and research: [offline culling research](../docs/research/offline-photo-culling.md).

## Package and verify

Create a fresh Python 3.12 environment on the target OS. If you have an older Cull environment, create a new one before building. The release uses one OpenCV distribution and a NumPy version compatible with MediaPipe.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt pyinstaller==6.22.3
.venv/Scripts/python.exe package_app.py --fetch-sface
.venv/Scripts/python.exe tools/smoke_package.py "dist/Studio Slate Cull/Studio Slate Cull.exe"
```

On Apple Silicon, use `.venv/bin/python` and pass `dist/Studio Slate Cull/Studio Slate Cull` to the smoke script. The packaging command verifies the three bundled model hashes and runs the compiled app’s `--self-check`. Only setup fetches missing SFace weights. The app performs analysis offline. Distribute the full `dist/Studio Slate Cull` directory, including its runtime files.

The Cull desktop GitHub Actions workflow targets Windows x64, Apple Silicon and Intel Mac. Intel
Mac uses the latest rawpy release with a CPython 3.12 Intel wheel in the pinned package range.
Keep artifacts internal until release signing and Apple notarization are configured, and validate
camera RAW support and keeper accuracy on eligible datasets. See the validation section below.

### Desktop update channel

Build with `--update-settings /path/to/slate-update.json` to enable automatic update checks. The
settings JSON contains `version` (three numeric components), `feed` (HTTPS URL), and `public_key`
(base64 Ed25519 public key, 32 decoded bytes). The feed response is a JSON object with `payload`
and `signature` values. Base64-encode the exact payload bytes and the Ed25519 signature of those
bytes. The decoded payload contains `version` and `installers`. Each installer entry has
`url`, `size` (integer bytes) and a lowercase `sha256` hex digest. Platform keys are
`windows-x64` for MSI and `macos-arm64` or `macos-x64` for PKG. Host the feed and installers on
the same HTTPS origin. Sign the native packages before computing the digests, and use a separate
release environment for signing the feed with the private key.

In an enabled build Slate checks on open and caches checks for 12 hours while the process is
running. It verifies the signed release notice, downloads the appropriate installer on request,
checks the size and digest, and offers the verified file. Close Slate before running its installer.
Local and unsigned builds require no network for editing and have no update feed by default.

After platform signing and macOS notarization, generate the feed with
`python tools/build_update_feed.py --version VERSION --feed HTTPS_FEED --key RELEASE_KEY_PEM --installer PLATFORM FILE HTTPS_URL --output manifest.json`.
Repeat `--installer` per platform. Publish installer files before switching the feed. Keep the
private key in release infrastructure and bundle only its public key with the app. Run an update
from the preceding signed release before opening distribution.

Successive exports use a fresh directory. Import collisions are reported and existing files are preserved.

## Production accuracy validation

Run the accuracy evaluator against an independently annotated event catalog.

```powershell
.venv/Scripts/python.exe evaluate_accuracy.py <event-folder> <labels.csv> --engine hybrid
```

Without a labels CSV, the evaluator compares Slate with your own picks and rejects stored in the event
catalog, and prints counts only (no file names):

```powershell
.venv/Scripts/python.exe evaluate_accuracy.py <event-folder> --engine hybrid --blind-album
```

`own_decisions` gives the precision and recall of AI suggestions against your picks, how often each flag
(including `no_subject` and `framing`) lands on your picks versus your rejects, and what Final Selection
covers (chapters, recurring people, shot types, flagged frames, duplicates). `--blind-album [N]` builds an
automatic selection of N photos (default: as many as your picks) on a temporary copy of the catalog with
your decisions and learned taste removed, and reports how many of your picks it found and how many of your
rejects it chose. The event and its catalog are not changed. A high `among_your_picks` count for a flag
means that check is too strict for your style; switch it off under **Cull criteria** and tell us the numbers.

The CSV has four columns: path, group, preferred, essential. Use event-relative paths, reviewer-defined group IDs, and 0 or 1 for both flags. Annotate groups before viewing suggestions. Include every frame in each measured group, including unreadable files. Mark all legitimate ties as preferred. Add an optional duplicate_group column when the comparison groups contain legitimate alternative angles. For quality precision and recall, add a flags column containing pipe-separated flags or an empty value for a clean frame. To measure face clustering, pass --faces with a CSV containing face_id and person labels from the catalog being evaluated. The evaluator reports scoring coverage, top-rank agreement, duplicate pair precision and recall, and how many must-keep frames made Final Selection or were sent to review. It opens the catalog read-only and prints counts.

Add an optional `scenario` column such as `baraat`, `jaimala`, `stage`, `portraits`, `haldi`,
`mehendi`, `mandir`, or `lagun` to see accuracy by function. Each report distinguishes essential
frames selected for delivery, sent to review, suggested only, scored but missed, or unscored.
This also separates preferred frames shown in AI Suggestions from those in Final Selection.

Compare Classic and Hybrid at the same photo limit using independently labelled weddings.
Split training, calibration, and final evaluation by whole wedding. Do not use frames from the
same wedding in more than one split. Start with a small ranking head trained on photographers'
preferred burst pairs and a separate duplicate verifier trained on genuine repeats versus
distinct camera angles. Review low-confidence labels before using them to remove picks.
Keep the existing models as baselines and make adoption depend on essential-frame retention,
false merges, review time and processing time on the supported hardware.

Compare against Wedza and at least one other shipping culler on the same held-out events. Use fresh catalogs and a clean local preference profile so feedback from the evaluation events cannot leak into the result. Record the profile and model checksum for every run. Track false merges and missed bursts separately, audit all missed essential frames, and time manual review through export. Publish per-event and per-camera results for Windows and Apple Silicon before making comparative accuracy claims.
