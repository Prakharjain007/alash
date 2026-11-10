"""Updated accuracy of the recommended pipeline (FaceFinder) vs the old A+ detector.

Detection: same 1000 WIDER val test images as every earlier number.
  AP and recall at 90% / 95% precision, by face size, plus "matchable" faces (>= 24 / 40 px).
Recognition: LFW 6000 pairs, FaceFinder -> align -> AuraFace, with mirror-averaged faceprints.

usage: python src/eval_final.py
"""
from __future__ import annotations

import json
import random
import time

import cv2
import numpy as np
from tqdm import tqdm

from eval_detection import DATA, average_precision, load_gt, match
from eval_recognition import lfw_path, pick_face, read_pairs, ten_fold
from improve_detection import recall_at_precision
from improve_recognition import tar_at_far
from pipeline import ROOT, AuraFace, FaceFinder, YuNetTiled, align

BUCKETS = {"all >=10px": (10, 1e9), "tiny 10-20px": (10, 20), "small 20-40px": (20, 40),
           "medium 40-80px": (40, 80), "large >80px": (80, 1e9),
           "matchable >=24px": (24, 1e9), "matchable >=40px": (40, 1e9)}


def detection():
    gt = load_gt(); names = sorted(gt); random.Random(0).shuffle(names); names = names[:1000]
    out = {}
    for key, det in {"A+ old (YuNet + tiles)": YuNetTiled(), "FaceFinder (new)": FaceFinder()}.items():
        recs = {b: [] for b in BUCKETS}; ngt = {b: 0 for b in BUCKETS}; t = 0.0
        for n in tqdm(names, desc=key):
            img = cv2.imread(str(DATA / "WIDER_val" / "images" / n))
            t0 = time.perf_counter(); b, s, _ = det(img); t += time.perf_counter() - t0
            for k, (lo, hi) in BUCKETS.items():
                r, c = match(b, s, gt[n], lo, hi); recs[k] += r; ngt[k] += c
        row = {"ms_per_image": 1000 * t / len(names)}
        for k in BUCKETS:
            row[f"AP {k}"] = average_precision(recs[k], ngt[k])[0]
            row[f"R@P90 {k}"] = recall_at_precision(recs[k], ngt[k], 0.90)
            row[f"R@P95 {k}"] = recall_at_precision(recs[k], ngt[k], 0.95)
        out[key] = row
        print(key, {k: round(v, 4) for k, v in row.items()})
    return out


def lfw():
    pairs, folds = read_pairs(); lab = np.array([l for *_, l in pairs])
    files = sorted({p for a, b, _ in pairs for p in (a, b)})
    det, aura = FaceFinder(), AuraFace()
    crops, missed, lms = {}, [], []
    for f in tqdm(files, desc="LFW FaceFinder"):
        img = cv2.imread(str(lfw_path(*f)))
        b, s, l = det(img)
        lm = pick_face(b, s, l, img.shape)
        if lm is None:
            missed.append(f); continue
        lms.append(lm); crops[f] = align(img, lm)
    for f in missed:
        crops[f] = align(cv2.imread(str(lfw_path(*f))), np.mean(lms, 0))
    keys = list(crops); c = [crops[k] for k in keys]
    e, ef = aura.embed(c), aura.embed([x[:, ::-1].copy() for x in c])
    em = e + ef; em /= np.linalg.norm(em, axis=1, keepdims=True)
    out = {"missed images": len(missed)}
    for name, E in {"base faceprint": e, "mirror faceprint": em}.items():
        d = dict(zip(keys, E)); s = np.array([float(d[a] @ d[b]) for a, b, _ in pairs])
        out[name] = {"LFW acc": ten_fold(s, lab, folds)[0], "TAR@FAR1e-3": tar_at_far(s, lab, 1e-3)}
    print(out)
    return out


if __name__ == "__main__":
    res = {"detection_WIDER_1000": detection(), "LFW_FaceFinder": lfw()}
    (ROOT / "results" / "final_pipeline.json").write_text(json.dumps(res, indent=2))
    print("saved")
