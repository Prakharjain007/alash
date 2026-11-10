"""Detection accuracy on WIDER FACE val (internal evaluation only - dataset is CC BY-NC-ND).

Metric: Average Precision at IoU >= 0.5, overall and per face-size bucket
(COCO-style: faces outside the bucket are ignored). Faces < 10 px high and faces
flagged "invalid" are ignored everywhere, as nobody can match them anyway.

Size buckets are face HEIGHT in pixels in the image the detector sees:
  tiny 10-20 px | small 20-40 px | medium 40-80 px | large > 80 px
In a wedding photo shot at 24 MP and judged at full res, back-row guests are
usually in the tiny/small range.

usage: python src/eval_detection.py --n 1000
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import cv2
import numpy as np
from tqdm import tqdm

from pipeline import DETECTORS, ROOT

DATA = ROOT / "data"
BUCKETS = {"all": (10, 1e9), "tiny 10-20px": (10, 20), "small 20-40px": (20, 40),
           "medium 40-80px": (40, 80), "large >80px": (80, 1e9)}


def load_gt():
    gt_file = DATA / "wider_face_split" / "wider_face_val_bbx_gt.txt"
    lines = gt_file.read_text().splitlines()
    out, i = {}, 0
    while i < len(lines):
        name = lines[i].strip(); n = int(lines[i + 1]); i += 2
        rows = []
        for _ in range(max(n, 1)):
            v = lines[i].split(); i += 1
            if n:
                x, y, w, h = map(float, v[:4]); invalid = int(v[7])
                rows.append([x, y, x + w, y + h, invalid])
        out[name] = np.array(rows, dtype=np.float32).reshape(-1, 5)
    return out


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ix1 = np.maximum(a[:, None, 0], b[None, :, 0]); iy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix2 = np.minimum(a[:, None, 2], b[None, :, 2]); iy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area = lambda r: (r[:, 2] - r[:, 0]) * (r[:, 3] - r[:, 1])
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def match(dets, scores, gt, lo, hi):
    """Returns per-detection (score, tp, ignore) and number of counted GT faces."""
    h = gt[:, 3] - gt[:, 1]
    ign_gt = (gt[:, 4] > 0) | (h < lo) | (h >= hi)
    order = np.argsort(-scores)
    dets, scores = dets[order], scores[order]
    used = np.zeros(len(gt), bool)
    res = []
    ious = iou(dets, gt[:, :4]) if len(gt) and len(dets) else np.zeros((len(dets), len(gt)))
    for d in range(len(dets)):
        # 1) best unused, counted face with IoU >= 0.5 -> true positive
        cand = np.where(~ign_gt & ~used & (ious[d] >= 0.5))[0] if len(gt) else []
        if len(cand):
            j = cand[np.argmax(ious[d, cand])]
            used[j] = True
            res.append((scores[d], 1, 0))
            continue
        # 2) overlaps an ignored face (too small / invalid / other bucket) -> ignore
        if len(gt) and np.any(ign_gt & (ious[d] >= 0.5)):
            res.append((scores[d], 0, 1))
        else:
            # 3) false positive, unless the detection itself is outside this size bucket
            dh = dets[d, 3] - dets[d, 1]
            res.append((scores[d], 0, int(dh < lo * 0.8 or dh >= hi * 1.25)))
    return res, int((~ign_gt).sum())


def average_precision(records, n_gt):
    r = np.array([x for x in records if not x[2]], dtype=np.float64).reshape(-1, 3)
    if n_gt == 0:
        return float("nan"), float("nan")
    r = r[np.argsort(-r[:, 0])]
    tp = np.cumsum(r[:, 1]); fp = np.cumsum(1 - r[:, 1])
    rec = tp / n_gt; prec = tp / np.maximum(tp + fp, 1e-9)
    mprec = np.concatenate([[0], prec, [0]]); mrec = np.concatenate([[0], rec, [rec[-1] if len(rec) else 0]])
    for i in range(len(mprec) - 2, -1, -1):
        mprec[i] = max(mprec[i], mprec[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    ap = float(np.sum((mrec[idx + 1] - mrec[idx]) * mprec[idx + 1]))
    return ap, float(rec[-1]) if len(rec) else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000, help="random val images (3226 = all)")
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()

    gt = load_gt()
    names = sorted(gt)
    random.Random(0).shuffle(names)
    names = names[: args.n]
    img_dir = DATA / "WIDER_val" / "images"

    results = {}
    for key, make in DETECTORS.items():
        if args.only and key not in args.only:
            continue
        det = make()
        recs = {b: [] for b in BUCKETS}; ngt = {b: 0 for b in BUCKETS}
        t_total = 0.0
        for name in tqdm(names, desc=key):
            img = cv2.imread(str(img_dir / name))
            t0 = time.perf_counter(); boxes, scores, _ = det(img); t_total += time.perf_counter() - t0
            for b, (lo, hi) in BUCKETS.items():
                r, n = match(boxes, scores, gt[name], lo, hi)
                recs[b] += r; ngt[b] += n
        row = {"ms_per_image": 1000 * t_total / len(names)}
        for b in BUCKETS:
            a, rc = average_precision(recs[b], ngt[b])
            row[f"AP {b}"] = a; row[f"maxRecall {b}"] = rc; row[f"faces {b}"] = ngt[b]
        results[key] = row
        print(key, json.dumps({k: round(v, 4) for k, v in row.items()}, indent=1))

    out = ROOT / "results" / "detection.json"
    old = json.loads(out.read_text()) if out.exists() else {}
    old.update(results); old["_images"] = args.n
    out.write_text(json.dumps(old, indent=2))
    print("saved", out)


if __name__ == "__main__":
    main()
