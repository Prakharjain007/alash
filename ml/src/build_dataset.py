"""Build a HIGH-QUALITY face recognition training set from unsorted wedding folders, with minimal human work.

Input  : <parent>/<wedding>/<any sub-folders>/<photos>
Output : <out>/dataset/<wedding>/person_0001/*.jpg   gold people, ready to train
         <out>/dataset/_shared/person_0001/*.jpg     people found in several weddings (train-only)
         <out>/review/<wedding>/person_xxxx/          borderline people (optional quick check)
         <out>/review.html                            one page: tick wrong faces -> decisions.json
         <out>/manifest.csv, <out>/dataset_report.md

Quality controls (all automatic)
  Faces   : detector confidence, face size, sharpness, exposure, landmark sanity, model quality (feature norm),
            near-duplicate burst shots removed
  Labels  : strict mutual-kNN graph + Chinese Whispers clustering
            CANNOT-LINK rule: two faces in the same photo are never the same person
            iterative outlier removal, safe merging of split people (only if they never appear together)
            purity tiers: gold (auto-accepted) / review (borderline) / reject
  Leakage : the same person across weddings (crew, family) is linked and kept out of the test weddings
  Balance : max faces per person, chosen from easy to hard so the model learns difficult conditions

Only the 'review' tier needs a human, and it is optional: training uses gold only by default.

Usage
  python build_dataset.py --parent "D:/MyWeddings" --out "D:/Photo Culling/ml/data/wedding_ds"
  python build_dataset.py --out ... --apply-review decisions.json      # after ticking faces in review.html
  python train.py --data "<out>/dataset" --aligned --identity-depth 2 --split-mode group
Re-runs are fast: detection and faceprints are cached per photo.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import random
import shutil
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facetrain.data import IMG_EXT  # noqa: E402
from facetrain.detect import FaceDetector, align, blur_score, frontal_score, imread_any  # noqa: E402
from facetrain.models import build_backbone, to_tensor  # noqa: E402

ML = Path(__file__).resolve().parents[1]


def log(m):
    print(time.strftime("[%H:%M:%S] ") + m, flush=True)


# =========================================================================== stage 1: faces (cached)
_tls = threading.local()


_gpu_det = None
_gpu_det_lock = threading.Lock()


def _detector(a):
    """GPU: one shared detector (GPU work serialised, decoding/aligning stays in the CPU threads).
    CPU: one OpenCV detector per thread. Both give the same faces (checked by compare_detectors.py)."""
    global _gpu_det
    if a.detector == "gpu":
        with _gpu_det_lock:
            if _gpu_det is None:
                from facetrain.detect_gpu import GpuFaceDetector
                _gpu_det = GpuFaceDetector(ML / "models" / "yunet.onnx", score_thr=0.6, min_face=a.min_face,
                                           batch=4)  # 4 tiles per GPU call: ~1.5 GB, leaves room for AuraFace
        return _gpu_det
    if not hasattr(_tls, "det"):
        _tls.det = FaceDetector(ML / "models" / "yunet.onnx", score_thr=0.6, min_face=a.min_face)
    return _tls.det


def landmark_ok(lm, box):
    """Reject impossible landmark layouts (false detections, extreme distortion)."""
    le, re, nose, lm_, rm = lm
    eye_d = np.linalg.norm(re - le)
    if eye_d < 0.15 * box[2] or eye_d > 0.8 * box[2]:
        return False
    if not (min(le[1], re[1]) - 0.1 * box[3] < nose[1] < max(lm_[1], rm[1]) + 0.1 * box[3]):
        return False
    return lm_[1] > le[1] and rm[1] > re[1]


def detect_photo(path: Path, a):
    img = imread_any(path)
    if img is None:
        return None, []
    out = []
    for f in _detector(a).detect(img, use_tiles=not a.no_tiles):
        if f.score < a.min_score or f.size < a.min_face or not landmark_ok(f.landmarks, f.box):
            continue
        crop = align(img, f.landmarks)
        g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        bright = float(g[20:100, 20:92].mean())
        out.append({"crop": crop, "box": [float(v) for v in f.box], "det": f.score, "size": f.size,
                    "blur": blur_score(crop), "frontal": frontal_score(f.landmarks), "bright": bright})
    return img.shape[:2], out


@torch.no_grad()
def faceprints(model, crops, dev, batch=64):
    """Normalised embedding (with flip) + raw feature norm (a learned image-quality signal)."""
    model.eval()
    embs, norms = [], []
    for i in range(0, len(crops), batch):
        x = to_tensor(crops[i:i + batch]).to(dev)
        with torch.autocast("cuda", enabled=dev.startswith("cuda")):
            f = model(x).float()
            f2 = model(torch.flip(x, dims=[3])).float()
        norms.append(f.norm(dim=1).cpu().numpy())
        embs.append(F.normalize(f + f2, dim=1).cpu().numpy())
    return np.concatenate(embs), np.concatenate(norms)


# =========================================================================== event discovery
def photo_time(p: Path):
    """Capture time from EXIF (header only, no pixel decoding); None if missing."""
    try:
        from PIL import Image
        with Image.open(p) as im:
            ex = im.getexif()
            v = ex.get_ifd(0x8769).get(36867) or ex.get(306)  # DateTimeOriginal, else DateTime
        if v:
            return time.mktime(time.strptime(str(v).strip()[:19], "%Y:%m:%d %H:%M:%S"))
    except Exception:
        pass
    return None


def discover_events(parent: Path, a):
    """Find events whatever the folder hierarchy:
       mode 'time' : inside each top-level folder, split photos where capture time jumps by > gap hours
                     (folders without EXIF times fall back to one group per photo folder)
       mode 'top'  : each top-level folder is one event
       mode 'leaf' : each folder that directly holds photos is one event"""
    tops = sorted([d for d in parent.iterdir() if d.is_dir()], key=lambda d: str(d).lower())
    loose = [p for p in parent.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXT]
    groups = []
    for top in tops + ([parent] if loose else []):
        photos = sorted(p for p in (top.rglob("*") if top != parent else loose)
                        if p.suffix.lower() in IMG_EXT and p.is_file())
        if not photos:
            continue
        if a.event_mode == "top":
            groups.append((top, photos))
            continue
        if a.event_mode == "time":
            times = {p: photo_time(p) for p in photos}
            have = [p for p in photos if times[p] is not None]
            if len(have) >= 0.6 * len(photos):
                have.sort(key=lambda p: times[p])
                cur = [have[0]]
                for prev, p in zip(have, have[1:]):
                    if times[p] - times[prev] > a.gap_hours * 3600:
                        groups.append((top, cur))
                        cur = []
                    cur.append(p)
                groups.append((top, cur))
                rest = [p for p in photos if times[p] is None]   # no timestamp: join the group of their folder
                if rest:
                    by_parent = defaultdict(list)
                    for i, (_, g) in enumerate(groups):
                        for p in g:
                            by_parent[p.parent].append(i)
                    for p in rest:
                        idx = by_parent.get(p.parent)
                        if idx:
                            groups[max(set(idx), key=idx.count)][1].append(p)
                continue
        by_folder = defaultdict(list)   # 'leaf' mode, or time mode without timestamps
        for p in photos:
            by_folder[p.parent].append(p)
        groups += [(top, v) for _, v in sorted(by_folder.items(), key=lambda kv: str(kv[0]).lower())]
    events = [(top, sorted(g)) for top, g in groups if len(g) >= a.min_event_photos]
    skipped = sum(len(g) for _, g in groups if len(g) < a.min_event_photos)
    log(f"Found {len(events)} events in {len(tops)} top-level folders (mode={a.event_mode}, gap={a.gap_hours}h); "
        f"{skipped} photos in tiny groups skipped")
    return events


def collect_faces(photos: list, cache: Path, model, model_tag, dev, a, label: str = ""):
    """Detect + align + score every face in an event. Cached per photo, so re-runs are quick."""
    if a.max_photos and len(photos) > a.max_photos:
        photos = sorted(random.Random(0).sample(photos, a.max_photos))
    cache.mkdir(parents=True, exist_ok=True)
    meta_file = cache / "faces.jsonl"
    done = {}
    if meta_file.exists():
        seen = set()   # an interrupted run can leave the same face twice: keep the first copy
        for line in meta_file.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            key = (r["photo"], r.get("id"))
            if key in seen:
                continue
            seen.add(key)
            done.setdefault(r["photo"], []).append(r)
    todo = [p for p in photos if str(p) not in done]
    log(f"{label}: {len(photos)} photos ({len(photos) - len(todo)} cached, {len(todo)} to scan)")
    t0 = time.time()
    with meta_file.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(a.threads) as pool:
        for i, (p, (shape, faces)) in enumerate(zip(todo, pool.map(lambda q: detect_photo(q, a), todo))):
            rows = []
            if not faces:
                rows.append({"photo": str(p), "none": True})
            for k, f in enumerate(faces):
                cid = hashlib.sha1(f"{p}|{k}".encode()).hexdigest()[:16]
                cv2.imencode(".jpg", f["crop"], [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tofile(str(cache / f"{cid}.jpg"))
                rows.append({"photo": str(p), "id": cid, **{k2: v for k2, v in f.items() if k2 != "crop"}})
            for r in rows:
                fh.write(json.dumps(r) + "\n")
                done.setdefault(r["photo"], []).append(r)
            if (i + 1) % 100 == 0:
                fh.flush()
                log(f"  scanned {i+1}/{len(todo)} ({(i+1)/(time.time()-t0):.1f} photos/s)")
    faces = [r for p in photos for r in done.get(str(p), []) if not r.get("none")]

    # faceprints, cached per model
    emb_file = cache / f"emb_{model_tag}.npz"
    ids = [r["id"] for r in faces]
    cached = {}
    if emb_file.exists():
        z = np.load(emb_file)
        cached = {k: (e, n) for k, e, n in zip(z["ids"], z["emb"], z["norm"])}
    need = [i for i in ids if i not in cached]
    if need:
        crops = [imread_any(cache / f"{i}.jpg") for i in need]
        if dev.startswith("cuda"):
            torch.cuda.empty_cache()  # free the detector's cached GPU memory first (4 GB card)
        E, N = faceprints(model, crops, dev, batch=32)
        cached.update({i: (e, n) for i, e, n in zip(need, E, N)})
        np.savez(emb_file, ids=np.array(list(cached)), emb=np.stack([v[0] for v in cached.values()]),
                 norm=np.array([v[1] for v in cached.values()]))
    E = np.stack([cached[i][0] for i in ids]) if ids else np.zeros((0, 512), np.float32)
    N = np.array([cached[i][1] for i in ids]) if ids else np.zeros(0)
    return faces, E, N


def quality_scores(faces, norms):
    """0..1 face quality: size, sharpness, exposure, detector confidence, model confidence (feature norm)."""
    if not faces:
        return np.zeros(0)
    size = np.array([f["size"] for f in faces])
    blur = np.array([f["blur"] for f in faces])
    bright = np.array([f["bright"] for f in faces])
    det = np.array([f["det"] for f in faces])
    s_size = np.clip((size - 40) / 80, 0, 1)
    s_blur = np.clip(np.log1p(blur) / np.log1p(300), 0, 1)
    s_exp = np.clip(1 - np.abs(bright - 130) / 110, 0, 1)
    lo, hi = np.percentile(norms, 5), np.percentile(norms, 95)
    s_norm = np.clip((norms - lo) / max(hi - lo, 1e-6), 0, 1)
    return 0.25 * s_size + 0.2 * s_blur + 0.15 * s_exp + 0.1 * det + 0.3 * s_norm


# =========================================================================== stage 2: grouping
def same_photo_sims(E, photos):
    by = defaultdict(list)
    for i, p in enumerate(photos):
        by[p].append(i)
    sims = []
    for idx in by.values():
        if len(idx) > 1:
            S = E[idx] @ E[idx].T
            v = S[np.triu_indices(len(idx), 1)]
            sims += v[v < 0.98].tolist()   # >0.98 = the same face detected twice, not two people
    return sims


def calibrate(E, photos, a, pooled_level=None):
    """Self-calibration: faces in the SAME photo are always different people, so their similarities give the
    'different person' level for this camera and model. The level pooled over ALL events is a floor; a large
    event may only raise it (stricter), never lower it - small events give noisy estimates."""
    sims = same_photo_sims(E, photos)
    if pooled_level is not None:
        T = max(pooled_level, float(np.percentile(sims, 99.9))) if len(sims) >= 2000 else pooled_level
        src = f"pooled over all events (+{len(sims)} pairs here)"
    elif len(sims) >= 200:
        T = float(np.percentile(sims, 99.9))
        src = f"same-photo pairs ({len(sims)})"
    else:
        T = 0.30
        src = "default (too few group photos)"
    th = {"impostor_level": T,
          "link": a.link if a.link is not None else T + a.link_margin,
          "outlier": a.outlier if a.outlier is not None else T + 0.04,
          "gold_p10": a.gold_p10 if a.gold_p10 is not None else T + 0.08,
          "gold_sep": a.gold_sep if a.gold_sep is not None else T + 0.10,
          "review_p10": a.review_p10 if a.review_p10 is not None else T + 0.03,
          "review_sep": a.review_sep if a.review_sep is not None else T + 0.18,
          "merge": a.merge if a.merge is not None else T + 0.10,  # was +0.22: left one person split in two
          "cross": a.cross if a.cross is not None else T + 0.28,
          "source": src}
    return th


def chinese_whispers(n, nbrs, iters=40, seed=0):
    rng = np.random.default_rng(seed)
    labels = np.arange(n)
    for _ in range(iters):
        changed = 0
        for i in rng.permutation(n):
            if not nbrs[i]:
                continue
            score = defaultdict(float)
            for j, w in nbrs[i]:
                score[labels[j]] += w
            best = max(score, key=score.get)
            if best != labels[i]:
                labels[i] = best
                changed += 1
        if not changed:
            break
    return labels


def group_people(E, photos, a, dev):
    """Strict graph clustering with the same-photo cannot-link rule."""
    n = len(E)
    X = torch.from_numpy(E).to(dev)
    k = min(a.k, n - 1)
    idx = np.zeros((n, k), np.int64)
    sim = np.zeros((n, k), np.float32)
    for s in range(0, n, 2048):
        S = X[s:s + 2048] @ X.T
        S[torch.arange(S.shape[0]), torch.arange(s, s + S.shape[0])] = -1
        v, i = S.topk(k, dim=1)
        idx[s:s + 2048], sim[s:s + 2048] = i.cpu().numpy(), v.cpu().numpy()
    nsets = [set(r) for r in idx]
    nbrs = [[] for _ in range(n)]
    for i in range(n):
        for j, sv in zip(idx[i], sim[i]):
            if sv >= a.link and i < j and i in nsets[j] and photos[i] != photos[j]:  # cannot-link same photo
                nbrs[i].append((j, float(sv)))
                nbrs[j].append((i, float(sv)))
    labels = chinese_whispers(n, nbrs)
    groups = defaultdict(list)
    for i, l in enumerate(labels):
        groups[l].append(i)
    return [g for g in groups.values() if len(g) >= 2], idx


def margin_filter(groups, E, margin=0.05):
    """Drop faces that are not clearly closer to their own person than to the next most similar person."""
    if len(groups) < 2:
        return groups
    C = np.stack([centroid(E, g) for g in groups])
    out = []
    for gi, g in enumerate(groups):
        S = E[g] @ C.T
        own = S[:, gi].copy()
        S[:, gi] = -1
        out.append([m for m, o, other in zip(g, own, S.max(1)) if o - other >= margin])
    return out


def neighbour_agreement(members, knn, k=10, min_frac=0.4):
    """Keep a face only if most of its nearest faces belong to the same person (removes single intruders)."""
    s = set(members)
    out = []
    for m in members:
        kk = min(k, len(members) - 1)
        if kk <= 0:
            continue
        frac = sum(1 for j in knn[m][:k] if j in s) / kk
        if frac >= min_frac:
            out.append(m)
    return out


def centroid(E, members):
    c = E[members].mean(0)
    return c / (np.linalg.norm(c) + 1e-9)


def clean_group(members, E, photos, q, a):
    """Iterative outlier removal + one face per photo (best one)."""
    for _ in range(3):
        if len(members) < 2:
            return members
        c = centroid(E, members)
        s = E[members] @ c
        keep = [m for m, v in zip(members, s) if v >= a.outlier]
        best = {}
        for m in keep:
            v = float(E[m] @ c)
            if photos[m] not in best or v > best[photos[m]][1]:
                best[photos[m]] = (m, v)
        new = [m for m, _ in best.values()]
        if set(new) == set(members):
            break
        members = new
    return members


def merge_split_people(groups, E, photos, a):
    """Merge groups that are clearly the same person and NEVER appear in the same photo."""
    merged = True
    while merged and len(groups) > 1:
        merged = False
        C = np.stack([centroid(E, g) for g in groups])
        P = [set(photos[m] for m in g) for g in groups]
        S = C @ C.T
        np.fill_diagonal(S, -1)
        order = np.dstack(np.unravel_index(np.argsort(-S, axis=None), S.shape))[0]
        for i, j in order:
            if S[i, j] < a.merge:
                break
            if i < j and not (P[i] & P[j]):
                groups[i] = groups[i] + groups[j]
                groups.pop(j)
                merged = True
                break
    return groups


def purity_stats(groups, E):
    C = np.stack([centroid(E, g) for g in groups]) if groups else np.zeros((0, 512))
    S = C @ C.T
    np.fill_diagonal(S, -1)
    stats = []
    for gi, g in enumerate(groups):
        s = E[g] @ C[gi]
        stats.append({"p10": float(np.percentile(s, 10)), "mean": float(s.mean()),
                      "nearest_other": float(S[gi].max()) if len(groups) > 1 else 0.0})
    return stats


def dedupe_and_sample(members, E, q, a):
    """Drop near-duplicate burst shots, then keep up to max_per_person spread from easy to hard."""
    members = sorted(members, key=lambda m: -q[m])
    kept = []
    for m in members:
        if all(E[m] @ E[k] < a.dup for k in kept):
            kept.append(m)
    if len(kept) <= a.max_per_person:
        return kept
    c = centroid(E, kept)
    order = sorted(kept, key=lambda m: -(E[m] @ c))
    pick = np.linspace(0, len(order) - 1, a.max_per_person).round().astype(int)
    return [order[i] for i in pick]


def tier_of(st, n, a):
    if n < a.min_images:
        return "reject"
    if st["p10"] >= a.gold_p10 and st["nearest_other"] <= a.gold_sep and n >= a.min_images:
        return "gold"
    if st["p10"] >= a.review_p10 and st["nearest_other"] <= a.review_sep:
        return "review"
    return "reject"


# =========================================================================== stage 3: write
def write_people(people, base: Path, cache: Path, faces, tag):
    rows = []
    for name, members, st in people:
        d = base / name
        d.mkdir(parents=True, exist_ok=True)
        for m in members:
            f = faces[m]
            dst = d / f"{f['id']}.jpg"  # no original file names in the dataset (source kept in manifest.csv)
            shutil.copyfile(cache / f"{f['id']}.jpg", dst)
            rows.append({"file": str(dst), "person": f"{base.name}/{name}", "tier": tag, "photo": f["photo"],
                         "box": json.dumps([round(v) for v in f["box"]]), "face_px": round(f["size"]),
                         "quality": round(float(f["q"]), 3), "group_p10": round(st["p10"], 3),
                         "nearest_other": round(st["nearest_other"], 3)})
    return rows


def write_review_html(out: Path, review_rows):
    by = defaultdict(list)
    for r in review_rows:
        by[r["person"]].append(r)
    parts = ["<!doctype html><html><head><meta charset='utf-8'><title>Dataset review</title><style>",
             "body{font-family:system-ui,sans-serif;margin:16px;background:#fafafa}h3{margin:20px 0 6px}",
             ".f{display:inline-block;position:relative;margin:2px}.f img{width:80px;height:80px;display:block;border:3px solid transparent}",
             ".f.bad img{border-color:#d33;opacity:.45}.p.badall .f img{opacity:.3}button{margin:4px}",
             "#bar{position:sticky;top:0;background:#fff;padding:8px;border-bottom:1px solid #ddd}</style></head><body>",
             f"<div id='bar'><b>{len(by)} borderline people</b> - click a face that is NOT this person; "
             "'Reject person' if the row is mixed. Then <button onclick='save()'>Download decisions.json</button></div>"]
    for person, rows in by.items():
        pid = html.escape(person)
        parts.append(f"<div class='p' data-p='{pid}'><h3>{pid} ({len(rows)}) "
                     f"<button onclick=\"this.closest('.p').classList.toggle('badall')\">Reject person</button></h3>")
        for r in rows:
            rel = Path(r["file"]).relative_to(out).as_posix()
            parts.append(f"<div class='f' data-f='{html.escape(rel)}' onclick=\"this.classList.toggle('bad')\">"
                         f"<img src='{html.escape(rel)}' loading='lazy'></div>")
        parts.append("</div>")
    parts.append("""<script>function save(){const d={reject_people:[],reject_faces:[]};
document.querySelectorAll('.p').forEach(p=>{if(p.classList.contains('badall'))d.reject_people.push(p.dataset.p);
else p.querySelectorAll('.f.bad').forEach(f=>d.reject_faces.push(f.dataset.f));});
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(d,null,1)],{type:'application/json'}));
a.download='decisions.json';a.click();}</script></body></html>""")
    (out / "review.html").write_text("\n".join(parts), encoding="utf-8")


def apply_review(out: Path, decisions: Path):
    d = json.loads(decisions.read_text(encoding="utf-8"))
    review, ds = out / "review", out / "dataset"
    for f in d.get("reject_faces", []):
        p = out / f
        if p.exists():
            p.unlink()
    for person in d.get("reject_people", []):
        shutil.rmtree(review / person, ignore_errors=True)
    moved = 0
    for wed in [x for x in review.iterdir() if x.is_dir()] if review.exists() else []:
        for person in [x for x in wed.iterdir() if x.is_dir()]:
            if len(list(person.glob("*.jpg"))) >= 5:
                dst = ds / wed.name / person.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(person), str(dst))
                moved += 1
    log(f"Applied review: {len(d.get('reject_faces', []))} faces and {len(d.get('reject_people', []))} people removed, "
        f"{moved} people moved into the dataset.")


# =========================================================================== main
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--parent", help="folder whose sub-folders are weddings")
    p.add_argument("--weddings", nargs="*", default=[])
    p.add_argument("--out", default=str(ML / "data" / "wedding_ds"))
    p.add_argument("--apply-review", default=None, help="decisions.json downloaded from review.html")
    p.add_argument("--model", default="auraface", help="'auraface' or a fine-tuned best.pt (for later rounds)")
    p.add_argument("--max-photos", type=int, default=0, help="sample N photos per wedding (0 = all)")
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--no-tiles", action="store_true")
    p.add_argument("--cache-root", default=str(ML / "cache" / "build"), help="where detections/faceprints are cached")
    p.add_argument("--detector", choices=["auto", "gpu", "cpu"], default="auto",
                   help="face detection on the GPU (same results, ~4x faster) or the CPU; auto = GPU if available")
    p.add_argument("--keep-names", action="store_true", help="use real event folder names instead of E001...")
    p.add_argument("--event-mode", choices=["time", "top", "leaf"], default="time",
                   help="time: split by capture-time gaps (any hierarchy); top: top-level folder = event; "
                        "leaf: every photo folder = event")
    p.add_argument("--gap-hours", type=float, default=24.0, help="time gap that starts a new event")
    p.add_argument("--dry-run", action="store_true", help="only list the events found (counts), then stop")
    p.add_argument("--min-event-photos", type=int, default=30, help="ignore groups smaller than this")
    # face quality
    p.add_argument("--min-face", type=int, default=40)
    p.add_argument("--min-score", type=float, default=0.75)
    p.add_argument("--min-blur", type=float, default=25.0)
    p.add_argument("--min-quality", type=float, default=0.35)
    # grouping
    p.add_argument("--k", type=int, default=20)
    # thresholds: leave unset to self-calibrate per wedding from same-photo pairs (recommended)
    p.add_argument("--link-margin", type=float, default=0.05, help="link = impostor level + margin")
    p.add_argument("--link", type=float, default=None, help="similarity to link two faces")
    p.add_argument("--outlier", type=float, default=None)
    p.add_argument("--merge", type=float, default=None, help="merge split groups above this centroid similarity")
    p.add_argument("--dup", type=float, default=0.97, help="near-duplicate (burst) similarity")
    p.add_argument("--margin", type=float, default=0.05, help="face must be this much closer to own person")
    p.add_argument("--cross", type=float, default=None, help="same person in two weddings")
    # tiers
    p.add_argument("--gold-p10", type=float, default=None)
    p.add_argument("--gold-sep", type=float, default=None)
    p.add_argument("--review-p10", type=float, default=None)
    p.add_argument("--review-sep", type=float, default=None)
    p.add_argument("--min-images", type=int, default=6)
    p.add_argument("--max-per-person", type=int, default=80)
    a = p.parse_args()
    if a.detector == "auto":
        a.detector = "gpu" if torch.cuda.is_available() else "cpu"
    out = Path(a.out)

    if a.apply_review:
        apply_review(out, Path(a.apply_review))
        return

    if not a.parent and not a.weddings:
        sys.exit("Give --parent or --weddings")
    events = discover_events(Path(a.parent), a) if a.parent else []
    for w in a.weddings:  # explicitly listed folders: each is one event
        w = Path(w)
        events.append((w, sorted(p for p in w.rglob("*") if p.suffix.lower() in IMG_EXT and p.is_file())))
    if a.dry_run:  # counts only, no names
        tops = sorted({str(t) for t, _ in events})
        for i, (t, ph) in enumerate(events, 1):
            print(f"  E{i:03d}: {len(ph):6,} photos  (top folder T{tops.index(str(t)) + 1:02d})")
        return
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    log(f"Face detection on {a.detector.upper()}, faceprints on {dev.upper()}")
    model_tag = "auraface" if a.model == "auraface" else hashlib.sha1(a.model.encode()).hexdigest()[:8]
    model = (build_backbone("auraface", ML / "models" / "auraface" / "glintr100.onnx") if a.model == "auraface"
             else build_backbone("checkpoint", a.model)).to(dev)

    for d in ("dataset", "review"):
        shutil.rmtree(out / d, ignore_errors=True)
    # privacy: real event names are replaced by E001, E002 ... everywhere (folders, logs, reports).
    # The lookup table stays on this PC in <out>/event_map.csv and is never printed.
    out.mkdir(parents=True, exist_ok=True)
    top_ids = {t: n for n, t in enumerate(sorted({str(t) for t, _ in events}), 1)}
    # T## = top-level folder (client), E### = event: training splits hold out whole T## folders
    labels = [f"T{top_ids[str(top)]:02d}_E{i:03d}" if not a.keep_names else f"{top.name}_{i:03d}"
              for i, (top, _) in enumerate(events, 1)]
    with (out / "event_map.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["event_id", "top_folder", "photos", "first_photo", "last_photo"])
        for ev, (top, ph) in zip(labels, events):
            wr.writerow([ev, str(top), len(ph), str(ph[0]), str(ph[-1])])
    all_rows, summary, gold_people = [], [], []   # gold_people: (wedding, name, centroid, members, faces, cache)
    # pass 1: faces + faceprints for every event (cached)
    collected = []
    for ev, (top, photos) in zip(labels, events):
        # cache per top-level folder, keyed by photo -> stays valid if event splitting settings change
        cache = Path(a.cache_root) / hashlib.sha1(str(Path(top).resolve()).encode()).hexdigest()[:12]
        faces, E, N = collect_faces(photos, cache, model, model_tag, dev, a, ev)
        if len(faces) >= 2:
            collected.append((ev, cache, faces, E, N))
    pooled = []
    for _, _, faces, E, _ in collected:
        pooled += same_photo_sims(E, [f["photo"] for f in faces])
    pooled_level = float(np.percentile(pooled, 99.9)) if len(pooled) >= 200 else 0.30
    log(f"Pooled different-person level over all events: {pooled_level:.3f} ({len(pooled)} same-photo pairs)")
    # pass 2: group people per event
    for ev, cache, faces, E, N in collected:
        q = quality_scores(faces, N)
        for f, v in zip(faces, q):
            f["q"] = float(v)
        good = [i for i, f in enumerate(faces) if f["q"] >= a.min_quality and f["blur"] >= a.min_blur]
        th = calibrate(E, [f["photo"] for f in faces], a, pooled_level)
        aw = argparse.Namespace(**{**vars(a), **{k: v for k, v in th.items() if k not in ("impostor_level", "source")}})
        log(f"  calibration from {th['source']}: different-person level {th['impostor_level']:.3f} -> "
            f"link {aw.link:.3f}, gold p10 {aw.gold_p10:.3f}, merge {aw.merge:.3f}")
        Eg, photos = E[good], [faces[i]["photo"] for i in good]
        groups, knn = group_people(Eg, photos, aw, dev)
        groups = [clean_group(g, Eg, photos, q[good], aw) for g in groups]
        groups = [g for g in groups if len(g) >= 2]
        groups = merge_split_people(groups, Eg, photos, aw)
        groups = [clean_group(g, Eg, photos, q[good], aw) for g in groups]
        groups = [neighbour_agreement(g, knn) for g in groups]
        groups = [g for g in groups if len(g) >= 2]
        groups = [g for g in margin_filter(groups, Eg, a.margin) if len(g) >= 2]
        stats = purity_stats(groups, Eg)
        tiers = defaultdict(list)
        for g, st in zip(groups, stats):
            g = dedupe_and_sample(g, Eg, q[good], aw)
            t = tier_of(st, len(g), aw)
            if t != "reject":
                tiers[t].append(([good[m] for m in g], st))
        n_gold, n_rev = len(tiers["gold"]), len(tiers["review"])
        for t in ("gold", "review"):
            tiers[t].sort(key=lambda x: -len(x[0]))
        for n, (members, st) in enumerate(tiers["gold"], 1):
            gold_people.append({"wedding": ev, "name": f"person_{n:04d}", "members": members, "st": st,
                                "c": centroid(E, members), "faces": faces, "cache": cache, "cross": aw.cross})
        rev = [(f"person_{n:04d}", m, st) for n, (m, st) in enumerate(tiers["review"], 1)]
        all_rows += write_people(rev, out / "review" / ev, cache, faces, "review")
        summary.append({"wedding": ev,"impostor_level": round(th["impostor_level"], 3),
                        "faces_found": len(faces), "good_faces": len(good),
                        "gold_people": n_gold, "review_people": n_rev,
                        "gold_faces": sum(len(m) for m, _ in tiers["gold"])})
        log(f"  {ev}: {len(faces)} faces, {len(good)} good -> {n_gold} gold people, {n_rev} borderline")

    # people appearing in several weddings (crew, family): link and keep train-only
    shared = []
    if len(gold_people) > 1:
        C = np.stack([g["c"] for g in gold_people])
        S = C @ C.T
        parent = list(range(len(gold_people)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        ev_of = np.array([g["wedding"] for g in gold_people])

        def best_in(i, ev):  # i's most similar person inside event ev
            idx = np.where(ev_of == ev)[0]
            return idx[int(np.argmax(S[i, idx]))]
        for i in range(len(gold_people)):
            for j in range(i + 1, len(gold_people)):
                thr = max(gold_people[i]["cross"], gold_people[j]["cross"])
                if ev_of[i] != ev_of[j] and S[i, j] >= thr \
                        and best_in(i, ev_of[j]) == j and best_in(j, ev_of[i]) == i:  # mutual best match only
                    parent[find(i)] = find(j)
        comps = defaultdict(list)
        for i in range(len(gold_people)):
            comps[find(i)].append(i)
        for comp in comps.values():
            if len(comp) > 1:
                shared.append(comp)
    shared_ids = {i for comp in shared for i in comp}
    for i, g in enumerate(gold_people):
        if i in shared_ids:
            continue
        all_rows += write_people([(g["name"], g["members"], g["st"])], out / "dataset" / g["wedding"],
                                 g["cache"], g["faces"], "gold")
    for n, comp in enumerate(shared, 1):
        for i in comp:
            g = gold_people[i]
            all_rows += write_people([(f"person_{n:04d}", g["members"], g["st"])], out / "dataset" / "_shared",
                                     g["cache"], g["faces"], "gold-shared")

    # manifest + report + review page
    out.mkdir(parents=True, exist_ok=True)
    if all_rows:
        with (out / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(all_rows[0]))
            wr.writeheader()
            wr.writerows(all_rows)
    write_review_html(out, [r for r in all_rows if r["tier"] == "review"])
    gold = [r for r in all_rows if r["tier"].startswith("gold")]
    people = len({r["person"] for r in gold})
    lines = ["# Wedding face dataset", "",
             f"Gold (auto-accepted, used for training): **{people} people, {len(gold)} face crops**",
             f"People in several weddings (train-only, `_shared`): {len(shared)}",
             f"Borderline (optional review): {len({r['person'] for r in all_rows if r['tier'] == 'review'})} people", "",
             "| Wedding | Different-person level | Faces found | Good faces | Gold people | Gold faces | Borderline people |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {s['wedding']} | {s['impostor_level']} | {s['faces_found']} | {s['good_faces']} | {s['gold_people']} | "
              f"{s['gold_faces']} | {s['review_people']} |" for s in summary]
    if gold:
        qs = np.array([r["quality"] for r in gold])
        px = np.array([r["face_px"] for r in gold])
        lines += ["", f"Face quality (gold): median {np.median(qs):.2f}; face size median {np.median(px):.0f}px",
                  "Thresholds self-calibrated per wedding from same-photo pairs (faces in one photo are different "
                  f"people). link margin={a.link_margin}, min_images={a.min_images}, max_per_person={a.max_per_person}"]
    (out / "dataset_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"Done. Gold: {people} people / {len(gold)} faces. Report: {out / 'dataset_report.md'}")
    log(f"Optional: open {out / 'review.html'} to rescue borderline people, then --apply-review decisions.json")
    log(f"Train:  python train.py --data \"{out / 'dataset'}\" --aligned --identity-depth 2 --split-mode group")


if __name__ == "__main__":
    main()
