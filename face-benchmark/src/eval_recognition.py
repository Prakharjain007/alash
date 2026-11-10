"""Recognition accuracy of the full pipelines (detect -> align -> AuraFace) on LFW.

LFW 6000 pairs, standard 10-fold protocol (threshold picked on 9 folds, tested on 1).
Both approaches use the SAME AuraFace model, so any difference comes from the
detector's landmarks (alignment quality) and from faces the detector misses.

Also runs AuraFace alone on pre-aligned AgeDB-30 (age gap) and CFP-FP (profile
faces) if the parquet files are in data/ - this is the model's own ceiling.

usage: python src/eval_recognition.py
"""
from __future__ import annotations

import io
import json
import time
from pathlib import Path

import cv2
import numpy as np
from sklearn.metrics import roc_auc_score
from tqdm import tqdm

from pipeline import DETECTORS, ROOT, AuraFace, align

DATA = ROOT / "data"


def read_pairs():
    lines = (DATA / "pairs.txt").read_text().split("\n")
    folds, per = map(int, lines[0].split())
    pairs = []
    for ln in lines[1:]:
        v = ln.split()
        if len(v) == 3:
            pairs.append(((v[0], int(v[1])), (v[0], int(v[2])), 1))
        elif len(v) == 4:
            pairs.append(((v[0], int(v[1])), (v[2], int(v[3])), 0))
    return pairs, folds


def lfw_path(name, idx):
    return DATA / "lfw_funneled" / name / f"{name}_{idx:04d}.jpg"


def ten_fold(sims: np.ndarray, labels: np.ndarray, folds: int = 10):
    idx = np.arange(len(sims)); accs, thrs = [], []
    fold_ids = np.array_split(idx, folds)
    cand = np.linspace(-0.2, 1.0, 1201)
    for f in range(folds):
        test = fold_ids[f]; train = np.setdiff1d(idx, test)
        acc_tr = [((sims[train] > t) == labels[train]).mean() for t in cand]
        t = cand[int(np.argmax(acc_tr))]
        accs.append(((sims[test] > t) == labels[test]).mean()); thrs.append(t)
    return float(np.mean(accs)), float(np.std(accs)), float(np.mean(thrs))


def pick_face(boxes, scores, lms, shape):
    """LFW: the person of interest is the face nearest the image centre."""
    if len(boxes) == 0:
        return None
    c = np.array([shape[1] / 2, shape[0] / 2])
    centres = (boxes[:, :2] + boxes[:, 2:]) / 2
    j = int(np.argmin(np.linalg.norm(centres - c, axis=1) - 5 * scores))
    return lms[j]


FALLBACK_LMS = None  # set from detected faces: mean landmarks on LFW (used when detection fails)


def lfw_eval(aura: AuraFace):
    pairs, folds = read_pairs()
    files = sorted({p for a, b, _ in pairs for p in (a, b)})
    labels = np.array([l for *_, l in pairs])
    results = {}
    for key, make in DETECTORS.items():
        det = make()
        crops, missed, lm_all = {}, [], []
        t0 = time.perf_counter()
        for f in tqdm(files, desc=f"LFW detect {key}"):
            img = cv2.imread(str(lfw_path(*f)))
            b, s, l = det(img)
            lm = pick_face(b, s, l, img.shape)
            if lm is None:
                missed.append(f); crops[f] = None; continue
            lm_all.append(lm); crops[f] = align(img, lm)
        t_det = time.perf_counter() - t0
        mean_lm = np.mean(lm_all, axis=0)
        for f in missed:  # standard practice: fall back to a fixed centre alignment
            crops[f] = align(cv2.imread(str(lfw_path(*f))), mean_lm)
        keys = list(crops)
        emb = dict(zip(keys, aura.embed([crops[k] for k in keys])))
        sims = np.array([float(emb[a] @ emb[b]) for a, b, _ in pairs])
        acc, std, thr = ten_fold(sims, labels, folds)
        results[key] = {
            "LFW accuracy": acc, "LFW std": std, "LFW threshold": thr,
            "LFW AUC": float(roc_auc_score(labels, sims)),
            "LFW missed images": len(missed), "LFW images": len(files),
            "detect ms/img (250x250)": 1000 * t_det / len(files),
        }
        print(key, results[key])
    return results


def prealigned_eval(aura: AuraFace, splits=("agedb_30", "cfp_fp")):
    import pandas as pd
    from PIL import Image
    out = {}
    for split in splits:
        files = list(DATA.glob(f"{split}-*.parquet"))
        if not files:
            continue
        df = pd.read_parquet(files[0])
        def dec(x):
            im = np.array(Image.open(io.BytesIO(x["bytes"])).convert("RGB"))[..., ::-1]
            return cv2.resize(im, (112, 112)) if im.shape[:2] != (112, 112) else im
        e1 = aura.embed([dec(x) for x in tqdm(df["image1"], desc=split)])
        e2 = aura.embed([dec(x) for x in df["image2"]])
        sims = (e1 * e2).sum(1); labels = df["target"].to_numpy()
        acc, std, _ = ten_fold(sims, labels)
        out[split] = {"accuracy": acc, "std": std, "pairs": len(df)}
        print(split, out[split])
    return out


def main():
    aura = AuraFace()
    res = {"pipelines_on_LFW": lfw_eval(aura), "AuraFace_prealigned": prealigned_eval(aura)}
    out = ROOT / "results" / "recognition.json"
    out.write_text(json.dumps(res, indent=2))
    print("saved", out)


if __name__ == "__main__":
    main()
