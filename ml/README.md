# Face model fine-tuning (local)

Everything runs on this PC. Code is in `src/`, models in `models/`, data in `data/`, results in `runs/`.

## What it does
1. **Finds the real face** in every photo: YuNet detector (MIT) + full-resolution tiles for small back-row faces,
   aligned to 112x112. In group photos it keeps the face that matches that person (centroid matching).
2. **Quality filter**: drops tiny (<32 px), blurry and low-confidence faces.
3. **Splits by person** into train / val / test, so the test uses people the model never saw.
4. **Measures the downloaded model first** (AuraFace-v1, plus OpenCV SFace and Intel 0095 baselines).
5. **Hybrid fine-tuning** of AuraFace-v1 (Apache-2.0):
   - AdaFace loss (quality-adaptive margin, robust to blur / dark / small faces)
   - distillation to the frozen original model (keeps general accuracy, avoids forgetting)
   - head initialised from each person's average face, progressive unfreezing, frozen BatchNorm,
     mixed precision, cosine learning rate with warm-up, early stopping
   - wedding augmentation: low light, stage colour casts, makeup, low resolution, blur, JPEG, veils, occlusions
   - optional mix of synthetic people (Vec2Face HSFace10K, MIT) to stop over-fitting small datasets
6. **Measures again** on the same tests and writes `report.md` (before vs after), `best.pt`, `finetuned.onnx`.

## Turning unsorted wedding folders into a training set (`build_dataset.py`)
Input: `<parent>/<wedding>/<any sub-folders>/<photos>`. No manual sorting needed.
```
..\.venv\Scripts\python.exe build_dataset.py --parent "D:/MyWeddings" --out "D:/Photo Culling/ml/data/wedding_ds"
```
Any folder hierarchy works: events are found automatically from photo capture times (EXIF) inside each top-level
folder (`--event-mode time`, new event after a `--gap-hours 24` gap); without timestamps each photo folder becomes a
group. Event names are anonymised to `E001, E002...` in all folders, logs and reports (lookup table only in
`event_map.csv`, which Claude is blocked from reading). Use `--event-mode top` if every top-level folder is exactly one event.

Automatic quality controls:
- faces: detector confidence, size >= 40 px, sharpness, exposure, landmark sanity, model quality score,
  near-duplicate burst shots removed
- labels: strict graph clustering; **faces in the same photo are never the same person** (cannot-link);
  outlier removal; split people merged only if they never appear together
- **self-calibrating**: each wedding's "different person" level is measured from same-photo pairs, so no
  thresholds need tuning per camera, lighting or model
- tiers: `dataset/` = gold (auto-accepted), `review/` = borderline (optional), rest discarded
- people seen in several weddings go to `dataset/_shared` and are kept out of the test weddings
- up to 80 faces per person, chosen from easy to hard; `manifest.csv` + `dataset_report.md` describe everything

Optional human step (only borderline people): open `review.html`, click wrong faces, download `decisions.json`, then
`build_dataset.py --out ... --apply-review decisions.json`. Re-runs are fast (detection and faceprints are cached).

Then train on whole-wedding hold-out:
```
..\.venv\Scripts\python.exe train.py --data "D:/Photo Culling/ml/data/wedding_ds/dataset" --aligned --identity-depth 2 --split-mode group --test 0.2 --val 0.1 --epochs 10 --lmdb ..\data\vec2face\HSFaces\hsface10k.lmdb --lmdb-classes 2000
```
Second round: re-run `build_dataset.py --model ..\runs\<run>\best.pt` to capture harder faces, then train again.

## Automatic tuning + final training (`tune.py`) - recommended
Trial and error, done automatically: many short trials with random settings (learning rates, distillation weight,
frozen layers, AdaFace vs ArcFace, margin, augmentation strength, layer-wise LR decay, class balancing), the best
third get longer runs, the best two longer still, then a full training with the winner and a before/after report.
Trials are scored only on validation events (0.6 x TAR@FAR=1e-3 + 0.4 x accuracy); test events stay untouched.
```
..\.venv\Scripts\python.exe tune.py --data "D:/Photo Culling/ml/data/wedding_ds/dataset" --aligned --identity-depth 2 --split-mode group --lmdb ..\data\vec2face\HSFaces\hsface10k.lmdb --lmdb-classes 1000 --trials 12 --final-epochs 15
```
Training is optimised for this PC: automatic batch size for the 4 GB GPU, mixed precision, cuDNN autotune, layer-wise
learning rates, EMA weights, warm-up + cosine schedule, early stopping, and `last.pt` every epoch
(`train.py ... --resume` continues after a crash or shutdown).

## Training folder layout
```
D:/faces/
  Priya/            <- one folder per person (any name)
    img1.jpg
    haldi/img7.jpg  <- nested folders are fine
  Rahul/
    ...
```
Use several roots with repeated `--data`, or `--pick` to choose folders in a dialog.
If the person is named by a deeper folder (e.g. `Wedding/Guests/Priya`), use `--identity-depth 3`.
Already-cropped faces: add `--aligned`.

## Commands (run from `D:\Photo Culling\ml\src`)
```
..\.venv\Scripts\python.exe train.py --eval-only                          # accuracy of downloaded models only
..\.venv\Scripts\python.exe train.py --pick                                # choose folders, fine-tune, compare
..\.venv\Scripts\python.exe train.py --data "D:/faces" --epochs 10 --lmdb ..\data\vec2face\HSFaces\hsface10k.lmdb --lmdb-classes 2000
..\.venv\Scripts\python.exe match.py --selfie me.jpg --photos "D:/Sharma Wedding" --model ..\runs\<run>\best.pt
```
Useful options: `--batch 16 --accum 4` if the GPU runs out of memory, `--kd 0.5` for more adaptation,
`--freeze 0.8` for very small datasets, `--balance` when some people have many more photos.

## Licences
- AuraFace-v1: Apache-2.0 (fal). YuNet: MIT. HSFace (Vec2Face): MIT. SFace: Apache-2.0 (weights disputed). Intel 0095: Apache-2.0.
- Public test sets (LFW, CFP-FP, AgeDB, CALFW, CPLFW) are research datasets: used here **only to measure**, never for training or shipping.
- Wedding photos used for training need consent from the people in them (DPDP Act).

## Integrated pipeline (`facepipe`) - what the app runs
```
photo upload -> FaceFinder (YuNet: 2048 px pass + full-resolution tiles for small faces + mirror pass, weighted box fusion)
             -> align -> quality gate (<24 px / blurry / low quality = "Maybe you" only)
             -> faceprint (fine-tuned AuraFace, mirror-averaged) -> event index (faceprints + boxes only, no crops)
             -> per-event thresholds from same-photo pairs (always different people)
             -> people groups inside the event (same-photo cannot-link, link >= max(sure + 0.06, 0.62))
guest search -> 1-3 selfies + "this is me" confirmations
             -> score = max(best selfie, averaged selfies, people group if the face already passes "maybe")
             -> "Your photos" (sure) and "Maybe you" (borderline or small faces). Selfies are never stored.
```
```
..\.venv\Scripts\python.exe facepipe_cli.py index  --photos "<event folder>" --out ..\indexes\<event>
..\.venv\Scripts\python.exe facepipe_cli.py search --index ..\indexes\<event> --selfie front.jpg --selfie turn.jpg --results r.json
..\.venv\Scripts\python.exe selftest_facepipe.py          # end-to-end check on the synthetic weddings
..\.venv\Scripts\python.exe eval_pipeline.py --run ..\runs\<run>   # weak spots + guest search on held-out weddings
```
Settings: `src/facepipe/config.py` (all defaults documented there). Training round 2 adds `--hard-weight` (oversample
dark, side-angle, soft and 64-128 px faces, the weak spots found by `eval_pipeline.py`).
