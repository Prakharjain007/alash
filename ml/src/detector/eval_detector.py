"""Step 3b - real detector accuracy on your corrected wedding labels. Prints scores only.

  python -m detector.eval_detector --labels ../data/det_labels/labels.json --map ../data/det_labels/photo_map.csv

Compares detector setups on the same photos: old (single pass + tiles, no mirror) vs FaceFinder (mirror + fusion)
at several score thresholds. Reports AP and recall at 90% / 95% precision per face size, plus seconds per photo.
Boxes labelled "ignore" (or under 16 px) are neither hits nor misses, as in WIDER FACE.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from collections import defaultdict

import numpy as np

from facetrain.detect import imread_any

from detector.common import SIZE_BUCKETS, finder, iou


def load_labels(path: str, id_map: dict) -> dict:
    gt = {}
    for task in json.loads(open(path, encoding="utf-8").read()):
        pid = task["data"].get("photo_id")
        if pid not in id_map:
            continue
        boxes, ignore = [], []
        anns = task.get("annotations") or []
        for r in (anns[0]["result"] if anns else []):
            v = r["value"]
            W, H = r["original_width"], r["original_height"]
            b = [v["x"] * W / 100, v["y"] * H / 100, v["width"] * W / 100, v["height"] * H / 100]
            (ignore if "ignore" in v.get("rectanglelabels", []) else boxes).append(b)
        gt[pid] = (np.array(boxes, np.float32).reshape(-1, 4), np.array(ignore, np.float32).reshape(-1, 4))
    return gt


def match(dets, scores, gt, ign, lo, hi):
    """-> list of (score, is_true_positive) for detections in the size bucket, number of GT faces in it."""
    size_g = np.minimum(gt[:, 2], gt[:, 3]) if len(gt) else np.zeros(0)
    in_b = (size_g >= lo) & (size_g < hi)
    out, used = [], np.zeros(len(gt), bool)
    order = np.argsort(-scores)
    ious = iou(dets, gt) if len(dets) and len(gt) else np.zeros((len(dets), len(gt)))
    ious_i = iou(dets, ign) if len(dets) and len(ign) else np.zeros((len(dets), 0))
    for i in order:
        j = int(np.argmax(ious[i])) if ious.shape[1] else -1
        if j >= 0 and ious[i, j] >= 0.5 and not used[j]:
            used[j] = True
            if in_b[j]:
                out.append((scores[i], 1))
            continue
        if ious_i.shape[1] and ious_i[i].max() >= 0.5:
            continue
        s = min(dets[i, 2], dets[i, 3])
        if lo <= s < hi:
            out.append((scores[i], 0))
    return out, int(in_b.sum())


def summarize(recs, n_gt):
    if not recs or not n_gt:
        return {"AP": float("nan"), "R@P90": float("nan"), "R@P95": float("nan")}
    r = sorted(recs, key=lambda x: -x[0])
    tp = np.cumsum([t for _, t in r]); n = np.arange(1, len(r) + 1)
    prec, rec = tp / n, tp / n_gt
    ap = float(np.sum((rec[1:] - rec[:-1]) * np.maximum.accumulate(prec[::-1])[::-1][1:])) + rec[0] * prec[0]
    at = lambda p: float(rec[prec >= p].max()) if (prec >= p).any() else 0.0  # noqa: E731
    return {"AP": ap, "R@P90": at(0.90), "R@P95": at(0.95)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labels", required=True)
    p.add_argument("--map", required=True)
    p.add_argument("--out", default=None)
    a = p.parse_args()
    id_map = {r["id"]: r["path"] for r in csv.DictReader(open(a.map, encoding="utf-8"))}
    gt = load_labels(a.labels, id_map)
    print(f"Labelled photos: {len(gt)}, faces: {sum(len(g[0]) for g in gt.values())}")
    setups = {"old: single pass + tiles": finder(0.3, mirror=False), "FaceFinder: mirror + fusion": finder(0.3)}
    report = {}
    for name, det in setups.items():
        recs, ngt, t = defaultdict(list), defaultdict(int), 0.0
        for pid, (g, ign) in gt.items():
            img = imread_any(id_map[pid])
            t0 = time.perf_counter(); faces = det(img); t += time.perf_counter() - t0
            d = np.array([f.box for f in faces], np.float32).reshape(-1, 4)
            s = np.array([f.score for f in faces], np.float32)
            for b, (lo, hi) in SIZE_BUCKETS.items():
                r, n = match(d, s, g, ign, lo, hi)
                recs[b] += r; ngt[b] += n
        report[name] = {b: {**summarize(recs[b], ngt[b]), "faces": ngt[b]} for b in SIZE_BUCKETS}
        report[name]["s/photo"] = t / max(len(gt), 1)
        print(f"\n{name}  ({report[name]['s/photo']:.2f} s/photo)")
        for b in SIZE_BUCKETS:
            m = report[name][b]
            print(f"  {b:20s} AP {100 * m['AP']:5.1f}%  R@P90 {100 * m['R@P90']:5.1f}%  R@P95 {100 * m['R@P95']:5.1f}%  ({m['faces']})")
    if a.out:
        open(a.out, "w", encoding="utf-8").write(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
