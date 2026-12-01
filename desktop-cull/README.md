# Studio Slate Cull

Offline culling for wedding and event photographers. Open the day's folder (JPEG, RAW or both) and
it suggests the best frame of every burst, flags soft focus, closed eyes, mid-speech frames,
duplicates and exposure problems, lines up every camera's clock, groups people, and exports the
keepers with XMP sidecars for Lightroom, Capture One or Photo Mechanic. Nothing is uploaded; source
photos are only ever read.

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

## What it does

- **Import card**: copies a card into the event (and a backup drive at the same time), checks every copy by checksum, resumes after an interruption; the card is never changed.
- **AI select**: per-burst keeper, sensitivity presets, review buckets (AI selected, Needs review, Duplicates, Blurred, Closed eyes, Mid-speech, Exposure), eye-first sharpness, compare view with eyes at full size.
- **Learns your taste**: your picks and rejects train a small local model that shifts future suggestions.
- **Multi-camera**: finds each body's clock offset by matching moments; pin it by hand when unsure.
- **People and VIPs**: faces grouped on this computer; VIP photos count for more.
- **Wedding story**: 30 to 150 highlights across named chapters, never two of the same moment.
- **Export**: verified copies (RAW + JPEG, RAW only or JPEG only), XMP stars/labels/rejects/keywords, CSV report; undo moves an export to the project bin.
- **Resumable**: results live in `<event>/.studioslate-cull/catalog.db`; a crash or closed lid loses only photos in flight.

Keyboard: arrows, Space (big view), P pick, X reject, U clear, 1–5 stars, 6–9 colour, C compare, A take the suggestion, Tab next burst, Ctrl+Z undo, ? help.

## Tests and speed

```powershell
.venv/Scripts/python.exe -m pytest tests -q
.venv/Scripts/python.exe benchmark.py --count 120 --size 6000x4000 --workers 1,4,auto
```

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

The Cull desktop GitHub Actions workflow builds Windows x64 and Apple Silicon artifacts and runs a synthetic event through the compiled app. Keep artifacts internal until release signing and Apple notarization are configured, and validate camera RAW support and keeper accuracy on eligible datasets. See the validation section below.

Successive exports use a fresh directory. Import collisions are reported and existing files are preserved.

## Production accuracy validation

Run the accuracy evaluator against an independently annotated event catalog.

```powershell
.venv/Scripts/python.exe evaluate_accuracy.py <event-folder> <labels.csv>
```

The CSV has four columns: path, group, preferred, essential. Use event-relative paths, reviewer-defined group IDs, and 0 or 1 for both flags. Annotate groups before viewing suggestions. Include every frame in each measured group, including unreadable files. Mark all legitimate ties as preferred. The evaluator reports scoring coverage, top-rank agreement, and how many must-keep frames the AI suggested. It opens the catalog read-only and prints counts.

Compare against Wedza and at least one other shipping culler on the same held-out events. Use fresh catalogs and a clean local preference profile so feedback from the evaluation events cannot leak into the result. Record the profile and model checksum for every run. Track false merges and missed bursts separately, audit all missed essential frames, and time manual review through export. Publish per-event and per-camera results for Windows and Apple Silicon before making comparative accuracy claims.
