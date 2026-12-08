# Offline AI culling: research, approaches and architecture

Updated 2026-12-01. The build lives in [`desktop-cull/`](../../desktop-cull/README.md).

## 1. Goal and reference

Goal: on an ordinary 8 GB laptop with no internet, take a wedding's 3,000 to 10,000 photos from one
or more cameras and reach a reviewed, exported set of keepers faster than doing it by hand, with
every AI decision explained and reversible.

Reference: Wedza Gallery 2 ([wedza.in/wedza-gallery](https://wedza.in/wedza-gallery)). Its desktop app
advertises:
- **Card handling:** verified card import with a simultaneous backup; USB or Wi-Fi tethering.
- **Multi-camera:** clock alignment that matches moments across 2 or 3 bodies.
- **AI Select:** checks soft focus (eyes first), closed eyes, mid-speech and duplicates, and picks the best frame per burst. It has Conservative, Balanced and Aggressive presets and review buckets, and you approve the result into a "Wedza Culled" folder.
- **People:** faces grouped on device, with VIP weighting.
- **Scenes:** ritual and scene labels.
- **Wedding Story:** 30 to 150 highlights by chapter.
- **AI Edit and Retouch.**
- **Export:** JPEG, WebP, TIFF or originals, with XMP.
- **Albums:** matches client picks back to local RAW files.

Its one published speed figure is 5,000 photos in about 7 to 8 minutes on an Apple M2 with 8 GB of
memory. Intel Macs don't get People. All AI runs offline.

## 2. Approaches considered

| # | Approach | Strengths | Weaknesses | Verdict |
| --- | --- | --- | --- | --- |
| A | **Classic image statistics only**: Laplacian or Tenengrad sharpness, exposure, hashes | Fast (decode-bound), tiny, explainable | Background bokeh reads as "soft"; can't see eyes or expressions | The base layer for every photo |
| B | **Face-aware cascade**: a small face detector, then landmarks or blendshapes on face crops | Judges what clients care about: sharp eyes, open eyes, closed mouths. Cost grows only with faces | Small or profile faces get missed; needs per-face calibration | **Chosen** for faces |
| C | **One large vision-language model** (CLIP or SigLIP ViT-B/L, LLaVA-class) per photo | Semantic: scenes, rituals, "best" composition | 100–500 ms per image on CPU, 0.3–1.5 GB of memory; poor at fine focus or blink differences between near-identical frames | Only on a few photos per chapter, for naming |
| D | **Learned aesthetic or quality models** (NIMA, MUSIQ, CLIP-IQA, LAION aesthetic head, Charm) | Rank "nice" photos | Trained on generic photos, not weddings; licences are often unclear (LAION heads, MobileCLIP research licence); IQA models are 100–675 MB | Not shipped. Replaced by D′ |
| D′ | **Personal preference ranker**: a logistic model on this photographer's own pick and reject decisions | Learns *their* taste; tiny; no licence issue; explainable feature weights | Needs about 30 or more decisions to start; per-photographer | **Chosen**: "Learn my taste" |
| E | **Cloud inference** (GPU API) | Any model size | Needs internet and upload: breaks the offline promise and DPDP posture; costs money | Rejected for culling. Optional later for editing only |
| F | **Hybrid local cascade with an optional heavy pass** | Cheap work on all photos; expensive work only where it changes decisions (faces, burst winners, chapter samples) | More code paths | **Chosen architecture** |

GPU paths (ONNX Runtime DirectML on Windows, CoreML on Mac) help heavy models but add driver
variance. INT8 gains depend on the CPU's instruction set ([study](https://arxiv.org/pdf/2609.16085)).
The chosen models are small enough that the CPU path is decode-bound, so GPU work is deferred until
real profiling shows model time dominating.

## 3. Chosen architecture

```
Card ──► Ingest (verified copy + backup, resumable) ──► Event folder (read-only from here on)
                                                         │
                            discover + pair RAW/JPEG ────┤
                                                         ▼
 Worker pool (cores−1, ≤1 per 0.4 GB free, halved on battery)       SQLite catalog (.studioslate-cull)
  per photo:                                                         ├ photos: metadata, features,
   1 decode 1500 px preview (JPEG 1/4 draft, RAW embedded JPEG)       │   hash, descriptor, decisions
   2 stats on 1024 px grey: tile sharpness, motion, exposure,         ├ faces: box, blink, speech,
     noise, dHash, 208-d layout+colour descriptor                     │   smile, gaze, eye sharpness,
   3 YuNet faces (640 px)                                             │   embedding, person
   4 faces ≥ 40 px: MediaPipe blendshapes on the crop                 ├ people, cameras, chapters
   5 faces ≥ 56 px: SFace embedding                                   └ history (undo)
   6 review copies (1500 px + 360 px JPEG)       ── saved as each photo finishes ──►
                                                         │
 Event pass (seconds): camera clock offsets ► bursts ► same-moment groups ► people clusters
                       ► scores and buckets (preset + VIP + learned taste) ► chapters ► [scene names]
                                                         ▼
 Review app (local server on 127.0.0.1 + token, keyboard-first) ► Export (verified copies, XMP, CSV,
 Highlights) ► Undo (moves to the project bin)
```

Key decisions:

- **Decode is the bottleneck, so decode less.** The JPEG draft decode asks for the long edge only, so a 24 MP frame decodes at 1/4 scale (1500×1000). This alone gave 2.2× on one core. RAW files use their embedded preview; full demosaic is never needed to cull. Review copies are JPEG because encoding is about 5× faster than WebP.
- **Rank within each camera.** Sharpness and noise are percentile ranks per body, so a phone, a 70-200 and a high-ISO second body are never compared on one absolute scale.
- **Eye-first focus.** When faces are measurable, the sharpness of the eye regions decides "soft". Otherwise the mean of the three sharpest image tiles does, so shallow depth of field isn't punished.
- **Expressions from blendshapes.**
  - Closed eyes need both eyes closed (`min(eyeBlinkLeft, eyeBlinkRight)`), so winks and squints don't count.
  - Mid-speech is `jawOpen − 0.6·smile`, so laughing doesn't count.
  - Only faces at least half the size of the largest face decide (group shots).
- **Clock alignment without user input.** Each camera's photos are matched to the main camera's by descriptor similarity of at least 0.92. Each match votes for a time difference in 2-second bins, and the median of the winning bin is the offset. It needs 4 or more agreeing pairs; otherwise the camera is marked "not matched" and the photographer pins one shared moment.
- **Bursts versus moments.** A burst is one camera, frames 3 seconds or less apart, and similar to the burst's first frame (the comparison to the first frame avoids drift). Moments merge bursts from all cameras that overlap in corrected time and look alike, so compare shows "the same moment from two cameras".
- **Explainable buckets.** Every flag has a reason string ("soft eyes, eyes closed, VIP"). "Needs review" covers a burst winner that is itself flagged, or whose top two frames are within the preset's margin.
- **Learned taste.** Picks and rejects become training rows (12 numeric features, never pixels), stored in `~/.studioslate-cull/taste.json` across events. The blend grows with the number of decisions, up to 60%.
- **Resumable, never destructive.**
  - Results are saved per photo, and a re-run analyses only new or changed files.
  - Ingest writes to a temporary name and renames only after the checksum matches.
  - Exports are verified copies, and undo moves an export to the bin.
- **Robust workers.** Model loading never raises. A worker that failed to start would otherwise be respawned forever and hang the scan (we hit this when a protobuf upgrade broke MediaPipe).

## 4. Models (all CPU, all licence-clean)

| Model | Use | Licence | Size |
| --- | --- | --- | --- |
| YuNet (OpenCV Zoo) | Faces | MIT | 0.2 MB |
| MediaPipe Face Landmarker v1 | Blink, mouth, smile, gaze, eye landmarks | Apache-2.0 | 3.8 MB |
| SFace (OpenCV Zoo) | People embeddings | Apache-2.0 | 37 MB |
| OpenCLIP ViT-B-32, LAION-2B (optional, one-time export) | Chapter names: Haldi, Mehendi, Sangeet, Pheras… | MIT | ~350 MB |

Deliberately avoided:
- InsightFace weights (non-commercial; CLAUDE.md hard rule 5).
- MobileCLIP (Apple research licence).
- LAION aesthetic linear heads (licence unconfirmed).
- AGPL YOLO.

The face-model interface is the same one the web app uses, so the fine-tuned AuraFace (Apache-2.0)
from `ml/` can replace SFace if People accuracy needs it. AuraFace is heavier: a ResNet-100 at about 250 MB.

## 4a. Better models and training (researched 2026-12-01)

Licences checked against model cards; confirm each LICENSE file again before bundling.

| Task | Today | Upgrade candidate | Licence | Verdict |
| --- | --- | --- | --- | --- |
| Find faces | YuNet | Keep YuNet; retrain SCRFD only on licensed data if back-row recall is poor | MIT | SCRFD pretrained weights are non-commercial; YOLO-face is AGPL |
| Same person | SFace | AuraFace-v1 (already fine-tuned in `ml/`: TAR@1e-3 0.508 to 0.566) | Apache-2.0 | Self-reported LFW 99.65%, independent runs lower (96.9% LFW, recall@1 0.927 vs 0.976 for buffalo_l). Training data undisclosed |
| Blink, mouth, gaze | MediaPipe blendshapes | Keep; add a small eye-crop classifier trained on the owner's corrections | Apache-2.0 | Best gain is calibration on real data |
| Overall look / taste | Hand features + logistic taste model | DINOv2 ViT-S/14 or SigLIP 2 B/16 embeddings + a per-studio taste head | Apache-2.0 (both) | Biggest expected gain. Run only on one frame per burst to stay fast |
| Chapter names | OpenCLIP ViT-B-32 | SigLIP 2 B/16-256 | Apache-2.0 | Better zero-shot accuracy at similar size |
| Aesthetic score | none | LAION improved-aesthetic-predictor head | Apache-2.0 (repo) | Trained on AVA/LAION ratings; generic, weaker than a studio's own taste model. Optional |

Not usable commercially: MobileCLIP / MobileCLIP2 (apple-amlr research licence), InsightFace packs,
Ultralytics YOLO, pyiqa-bundled IQA weights whose upstream licences vary.

**Training plan (in order of payoff):**
1. Taste head from past events: delivered photos = keep, the rest of each burst = skip. No hand labelling.
   Trained on the studio's own machine; photos never leave it.
2. Threshold calibration (blur, blink, mid-speech, exposure) against the owner's corrections.
3. Eye-crop blink classifier from correction data (tiny CNN, ONNX, CPU).
4. AuraFace fine-tune continued in `ml/` (needs consented data; DPDP rules apply).

## 5. Results so far (generated images only)

Hardware: Windows, Ryzen 9 5900HX, 16 logical cores, about 2.4 GB of free memory during the run.
120 synthetic 6000×4000 JPEGs (5.4 MB each), full pass:

| Setting | Before the decode fix | After |
| --- | --- | --- |
| 1 worker | 3.0 photos/s | **6.6 photos/s** |
| 4 workers | 7.4 photos/s | **13.4 photos/s** |
| Auto (6 workers here) | n/a (planner chose 1) | **15.1 photos/s ≈ 5,000 photos in 5.5 min** |

Generated images contain no faces, so these runs carry no face-model cost. Real weddings add per-face
time (landmarks plus embedding, budgeted at about 10–20 ms per judged face, up to 8 faces per photo).
That must be measured on real events before any claim against Wedza's 7–8 minutes.

**Subject, framing and album coverage (2026-12-08).** Each photo now also gets subject-aware
measurements on its 1024 px working copy: spectral-residual saliency, the Crete-Roffet no-reference
blur metric along rows and columns (a gap between them means motion blur), Laplacian energy and
structure-tensor coherence on the faces or salient region, entropy/blank tiles/edge density for empty
frames, and Hough lines for horizon tilt. They are plain OpenCV/NumPy statistics: no new model files or
licences. Sharpness is judged against the 75th percentile of the same camera (and chapter, once it has 30
or more frames). New soft categories **No subject** and **Framing** can be switched off per event. Final
Selection is a lazy-greedy pick that values new functions, chapters, the couple, VIPs, recurring people,
groups, shot types (portrait, group, candid, detail, wide) and new 10-minute segments, and discounts
near-duplicates of photos already chosen; each automatic pick stores its reasons. Older catalogs are
measured from cached previews on the next open, without re-running faces.

Same machine, 300 generated 6000×4000 JPEGs, run back to back: before 14.7 photos/s with 4 workers and
4.8–5.6 with 1; after 13.3 and 4.6. The new measurements take about 12 ms per photo on one core (up to
about 25 ms on busy, line-rich scenes, where the horizon search does most work); the event pass stays under
0.1 s. `evaluate_accuracy.py <event> --blind-album` reports counts against the photographer's own picks
for real events.

Tests (7, all passing): two-camera clock offset found to ±2 s; bursts and cross-camera moments; soft
and blown frames flagged; one keeper per burst; resume skips finished photos; closed-eye, VIP and
learned-taste paths; decisions with undo; verified export with XMP and CSV; export undo; highlights
(time order, one per moment); verified, resumable ingest that leaves the card byte-identical; review
server token guard and full flow; and the scene-label path with a stand-in model.

## 6. Parity with the reference

| Wedza Gallery feature | Studio Slate Cull |
| --- | --- |
| Verified card import plus simultaneous backup | ✅ Plus resume and a manifest. Card eject is left to the OS |
| Tethering (USB or Wi-Fi) | 🟡 Folder-watch tethering built: imports from the camera software's folder with the verified copy, backup, manifest and live scoring, and resumes after a restart. Camera SDK tethering is not built |
| Multi-camera clock alignment | ✅ Automatic, with a manual pin; time zones from `OffsetTimeOriginal` |
| AI Select: blur (eyes first), closed eyes, mid-speech, duplicates, best per burst | ✅ Plus exposure flags and a "why" on every photo |
| Conservative, Balanced and Aggressive presets | ✅ Re-scoring is instant, with no re-analysis |
| Review buckets, P/X, compare | ✅ Plus stars, colour labels, eye crops at full size, same moment across cameras, "take suggestion" (A) |
| Approve into a culled folder | ✅ RAW+JPEG, RAW or JPEG; verified copies |
| People and VIP weighting | ✅ All platforms (Wedza: not on Intel Macs) |
| Scene and ritual names | 🟡 Optional OpenCLIP pass by chapter; not bundled (350 MB); stand-in tested only |
| Wedding Story, 30–150 highlights | ✅ Diversity by moment and by descriptor, VIP and pick weighting, one folder per chapter |
| XMP for Lightroom, Capture One, Photo Mechanic | ✅ Rating, reject (−1), colour label, keywords (people, chapter) |
| One undo for everything | 🟡 Decisions and exports; ingest is append-only |
| Battery-aware throttling | ✅ Halves workers on battery; battery saver switch |
| **Learns the photographer's taste** | ✅ **Not in the reference** |
| AI Edit, AI Retouch, album design | ❌ Out of scope for culling; see §8 |
| Client album picks to local RAW | 🟡 In the web app's selection export; not yet wired to this app |

## 7. Validation needed (real data, by the owner)

Real wedding photos must not be opened in development (CLAUDE.md hard rule 1), so accuracy can't be
judged here. To measure it, run on events the photographer has consent for, and keep the outputs as
numbers only:

1. **Accuracy against the photographer's own culls:** top-1 agreement per burst, recall of photos they kept, false "closed eyes" and "soft" flags. A labelled export from their usual tool is enough.
2. **Calibration of the blink and speech thresholds per preset,** especially for spectacles, dim receptions, side profiles and dark skin under warm light.
3. **Speed:**
   - 5,000 mixed JPEG/RAW frames with faces, cold and warm, on 8 GB Windows and Apple-silicon machines (`benchmark.py` for synthetic runs, `python -m cull.pipeline <folder>` for real ones).
   - Report peak memory.
4. **Clock alignment on real two- and three-body weddings** where the true offsets are known.

## 8. Next steps

- Import of client album picks to RAW from the web app. (The folder watcher for tethered shooting is built; camera SDK tethering stays out of scope.)
- Package with PyInstaller for Windows and macOS, and code signing. Later, wrap the same local server in the planned Tauri 2 shell (no stack change: the engine stays Python).
- If real profiling shows model time dominating: ONNX Runtime with DirectML or CoreML for SFace/CLIP, and INT8 where the CPU supports it.
- Editing and retouch: a separate, larger project (recipes, masks, colour science). Not part of culling.
