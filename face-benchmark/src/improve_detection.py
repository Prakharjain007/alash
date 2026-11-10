"""Item 2: lower the detection threshold, then double-check uncertain faces.

Compared on the same WIDER FACE val images as eval_detection.py:
  base      YuNet+tiles, score >= 0.3 (what eval_detection.py measured)
  low       YuNet+tiles, score >= 0.15, no checking (more faces, more junk)
  low+check YuNet+tiles, score >= 0.15, and every face below 0.6 is double-checked:
              - zoom into the face (so it is ~80 px tall) with context and run YuNet again
              - face-shape sanity: eyes above nose above mouth, sensible eye distance
            a confirmed face keeps max(score, re-check score); an unconfirmed one is
            heavily down-weighted.

Reported per size bucket:
  AP                        overall quality (higher = better)
  recall @ 90% precision    faces found when at most 1 in 10 detections may be wrong
  recall @ 95% precision    same, stricter
These "recall @ precision" numbers are what the product actually feels like.

usage: python src/improve_detection.py --n 1000
"""
from __future__ import annotations

import argparse
import json
import random
import time

import cv2
import numpy as np
from tqdm import tqdm

from eval_detection import BUCKETS, DATA, average_precision, iou, load_gt, match
from pipeline import ROOT, YuNet, YuNetTiled


def recall_at_precision(records, n_gt, target):
    r = np.array([x for x in records if not x[2]], dtype=np.float64).reshape(-1, 3)
    if n_gt == 0 or len(r) == 0:
        return float("nan")
    r = r[np.argsort(-r[:, 0])]
    tp = np.cumsum(r[:, 1]); fp = np.cumsum(1 - r[:, 1])
    prec = tp / (tp + fp); rec = tp / n_gt
    ok = prec >= target
    return float(rec[ok].max()) if ok.any() else 0.0


def plausible(lm: np.ndarray, box: np.ndarray) -> bool:
    w = box[2] - box[0]
    eye_y = (lm[0, 1] + lm[1, 1]) / 2
    mouth_y = (lm[3, 1] + lm[4, 1]) / 2
    eye_dist = np.linalg.norm(lm[0] - lm[1])
    return bool(eye_y < lm[2, 1] + 0.05 * w and lm[2, 1] < mouth_y + 0.05 * w
                and 0.12 * w < eye_dist < 0.9 * w and lm[0, 0] < lm[1, 0])


class Checker:
    def __init__(self, target_h: int = 80, context: float = 2.5, below: float = 0.6):
        self.yn = YuNet(score_thr=0.3)
        self.target_h, self.context, self.below = target_h, context, below

    def __call__(self, img, boxes, scores, lms):
        H, W = img.shape[:2]
        new = scores.copy()
        for i in np.where(scores < self.below)[0]:
            b = boxes[i]; w, h = b[2] - b[0], b[3] - b[1]
            side = max(w, h) * self.context
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            x0, y0 = int(max(cx - side / 2, 0)), int(max(cy - side / 2, 0))
            x1, y1 = int(min(cx + side / 2, W)), int(min(cy + side / 2, H))
            crop = img[y0:y1, x0:x1]
            if crop.size == 0:
                new[i] *= 0.3; continue
            z = self.target_h / max(h, 1)
            crop = cv2.resize(crop, None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC)
            rb, rs, _ = self.yn(crop)
            confirmed = 0.0
            if len(rb):
                rb = rb / z + [x0, y0, x0, y0]
                ov = iou(b[None], rb)[0]
                if ov.max() >= 0.4:
                    confirmed = float(rs[ov.argmax()])
            ok_shape = plausible(lms[i], b)
            if confirmed > 0 and ok_shape:
                new[i] = max(scores[i], confirmed)
            elif confirmed > 0 or ok_shape:
                new[i] = scores[i] * 0.6
            else:
                new[i] = scores[i] * 0.2
        return new


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1000)
    args = ap.parse_args()
    gt = load_gt(); names = sorted(gt); random.Random(0).shuffle(names); names = names[: args.n]
    img_dir = DATA / "WIDER_val" / "images"

    det_base = YuNetTiled(score_thr=0.3)
    det_low = YuNetTiled(score_thr=0.15)
    check = Checker()
    variants = ["base (thr 0.3)", "low (thr 0.15)", "low + double-check"]
    recs = {v: {b: [] for b in BUCKETS} for v in variants}
    ngt = {b: 0 for b in BUCKETS}
    times = {v: 0.0 for v in variants}
    n_checked = 0

    for name in tqdm(names, desc="detect"):
        img = cv2.imread(str(img_dir / name))
        t0 = time.perf_counter(); bb, sb, _ = det_base(img); times[variants[0]] += time.perf_counter() - t0
        t0 = time.perf_counter(); bl, sl, ll = det_low(img); t_low = time.perf_counter() - t0
        times[variants[1]] += t_low
        t0 = time.perf_counter(); sc = check(img, bl, sl, ll); times[variants[2]] += t_low + time.perf_counter() - t0
        n_checked += int((sl < 0.6).sum())
        for b, (lo, hi) in BUCKETS.items():
            for v, (bx, s) in zip(variants, [(bb, sb), (bl, sl), (bl, sc)]):
                r, n = match(bx, s, gt[name], lo, hi)
                recs[v][b] += r
            ngt[b] += n

    out = {"_images": args.n, "_faces_double_checked_per_image": n_checked / len(names)}
    for v in variants:
        row = {"ms_per_image": 1000 * times[v] / len(names)}
        for b in BUCKETS:
            row[f"AP {b}"] = average_precision(recs[v][b], ngt[b])[0]
            row[f"R@P90 {b}"] = recall_at_precision(recs[v][b], ngt[b], 0.90)
            row[f"R@P95 {b}"] = recall_at_precision(recs[v][b], ngt[b], 0.95)
        out[v] = row
        print(v, json.dumps({k: round(x, 4) for k, x in row.items()}, indent=1))
    (ROOT / "results" / "improve_detection.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
