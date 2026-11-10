"""Accuracy measurement for any face model.

Metrics
  verification (public pair sets LFW / CFP-FP / AgeDB / CALFW / CPLFW, and your own test split):
    - 10-fold accuracy (threshold chosen on 9 folds, tested on the 10th) - the standard protocol
    - ROC AUC
    - TAR @ FAR = 1e-2, 1e-3, 1e-4   (how many true matches are found while allowing that rate of wrong matches)
  identification (your own test split): rank-1 / rank-5 - "the selfie finds the right person first"

Models that can be compared
  auraface / mobilefacenet / checkpoint (PyTorch), sface (OpenCV), intel0095 (OpenVINO)
"""
from __future__ import annotations

import glob
import random
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from .detect import imread_any

PUBLIC_SETS = ["lfw", "cfp_fp", "agedb_30", "calfw", "cplfw"]


# --------------------------------------------------------------------------- embedders
class TorchEmbedder:
    def __init__(self, model, device):
        self.model, self.device = model, device

    def __call__(self, crops):
        from .models import embed
        return embed(self.model, crops, self.device)


class SFaceEmbedder:
    def __init__(self, path):
        self.rec = cv2.FaceRecognizerSF.create(str(path), "")

    def __call__(self, crops):
        out = []
        for c in crops:
            f = self.rec.feature(c).reshape(-1) + self.rec.feature(np.ascontiguousarray(c[:, ::-1])).reshape(-1)
            out.append(f / (np.linalg.norm(f) + 1e-9))
        return np.array(out, np.float32)


class OpenVinoEmbedder:
    """Intel face-reidentification-retail-0095 (128x128 BGR input)."""

    def __init__(self, xml_path):
        import openvino as ov
        core = ov.Core()
        self.model = core.compile_model(core.read_model(str(xml_path)), "CPU")
        self.out = self.model.output(0)

    def __call__(self, crops):
        res = []
        for i in range(0, len(crops), 1):
            c = cv2.resize(crops[i], (128, 128))
            x = np.stack([c, c[:, ::-1]]).transpose(0, 3, 1, 2).astype(np.float32)
            e = np.asarray(self.model([x[0:1]])[self.out]).reshape(-1) + np.asarray(self.model([x[1:2]])[self.out]).reshape(-1)
            res.append(e / (np.linalg.norm(e) + 1e-9))
        return np.array(res, np.float32)


# --------------------------------------------------------------------------- metrics
def _roc(scores, labels):
    order = np.argsort(-scores)
    s, l = scores[order], labels[order]
    tp = np.cumsum(l)
    fp = np.cumsum(1 - l)
    P, N = max(l.sum(), 1), max((1 - l).sum(), 1)
    return fp / N, tp / P, s


def verification_metrics(scores: np.ndarray, labels: np.ndarray, folds: int = 10, seed: int = 0) -> dict:
    scores, labels = np.asarray(scores, np.float64), np.asarray(labels, np.int64)
    idx = np.arange(len(scores))
    np.random.default_rng(seed).shuffle(idx)
    parts = np.array_split(idx, folds)
    thresholds = np.linspace(-1, 1, 801)
    accs = []
    for k in range(folds):
        test = parts[k]
        train = np.concatenate([parts[j] for j in range(folds) if j != k])
        tr_acc = [((scores[train] >= t) == labels[train]).mean() for t in thresholds]
        t = thresholds[int(np.argmax(tr_acc))]
        accs.append(((scores[test] >= t) == labels[test]).mean())
    fpr, tpr, _ = _roc(scores, labels)
    both = labels.min() != labels.max()
    auc = float(np.trapezoid(np.concatenate([[0], tpr]), np.concatenate([[0], fpr]))) if both else float("nan")
    out = {"accuracy": float(np.mean(accs)), "accuracy_std": float(np.std(accs)), "auc": auc,
           "pairs": int(len(scores)), "negatives": int((labels == 0).sum())}
    for far in (1e-2, 1e-3, 1e-4):
        if (labels == 0).sum() * far >= 1:
            ok = fpr <= far
            out[f"tar@far={far:g}"] = float(tpr[ok].max()) if ok.any() else 0.0
    return out


# --------------------------------------------------------------------------- public pair sets
def load_pairs(eval_dir: str, name: str, limit: int | None = None):
    import pyarrow.parquet as pq
    f = glob.glob(str(Path(eval_dir) / f"{name}-*.parquet"))
    if not f:
        return None
    t = pq.read_table(f[0]).to_pylist()
    if limit and limit < len(t):
        # files are ordered (positives first) -> take a balanced, seeded random sample
        rng = random.Random(0)
        pos = [r for r in t if int(r["target"]) == 1]
        neg = [r for r in t if int(r["target"]) == 0]
        t = rng.sample(pos, min(len(pos), limit // 2)) + rng.sample(neg, min(len(neg), limit - limit // 2))
    dec = lambda b: cv2.imdecode(np.frombuffer(b["bytes"], np.uint8), cv2.IMREAD_COLOR)
    a = [cv2.resize(dec(r["image1"]), (112, 112)) for r in t]
    b = [cv2.resize(dec(r["image2"]), (112, 112)) for r in t]
    y = np.array([int(r["target"]) for r in t])
    return a, b, y


def eval_public(embedder, eval_dir: str, sets=PUBLIC_SETS, limit: int | None = None, log=print) -> dict:
    res = {}
    for name in sets:
        data = load_pairs(eval_dir, name, limit)
        if data is None:
            log(f"  [skip] {name} not found")
            continue
        a, b, y = data
        ea, eb = embedder(a), embedder(b)
        res[name] = verification_metrics((ea * eb).sum(1), y)
        log(f"  {name:9s} acc={res[name]['accuracy']*100:.2f}%  auc={res[name]['auc']:.4f}")
    return res


# --------------------------------------------------------------------------- custom test split
def eval_custom(embedder, rows: list[dict], max_neg: int = 200_000, seed: int = 0, log=print) -> dict:
    """rows: [{'crop', 'identity'}] from the held-out test split."""
    if not rows:
        return {}
    crops, ids = [], []
    for r in rows:
        im = imread_any(r["crop"])
        if im is not None:
            crops.append(cv2.resize(im, (112, 112)) if im.shape[:2] != (112, 112) else im)
            ids.append(r["identity"])
    E = embedder(crops)
    ids = np.array(ids)
    by = defaultdict(list)
    for i, k in enumerate(ids):
        by[k].append(i)

    # verification pairs
    rng = random.Random(seed)
    pos = [(i, j) for v in by.values() for a, i in enumerate(v) for j in v[a + 1:]]
    if len(pos) > 100_000:
        pos = rng.sample(pos, 100_000)
    n = len(ids)
    neg = set()
    want = min(max_neg, max(len(pos) * 10, 1000))
    tries = 0
    while len(neg) < want and tries < want * 5:
        i, j = rng.randrange(n), rng.randrange(n)
        tries += 1
        if ids[i] != ids[j]:
            neg.add((min(i, j), max(i, j)))
    pairs = pos + list(neg)
    s = np.array([E[i] @ E[j] for i, j in pairs])
    y = np.array([1] * len(pos) + [0] * len(neg))
    out = {"verification": verification_metrics(s, y) if len(pos) else {}}

    # identification: first image per person = gallery (like a guest selfie), rest = probes
    gal_ids, gal = [], []
    probes = []
    for k, v in by.items():
        if len(v) < 2:
            continue
        gal_ids.append(k)
        gal.append(E[v[0]])
        probes += [(k, i) for i in v[1:]]
    if gal and probes:
        G = np.stack(gal)
        gal_ids = np.array(gal_ids)
        r1 = r5 = 0
        for k, i in probes:
            order = np.argsort(-(G @ E[i]))
            r1 += gal_ids[order[0]] == k
            r5 += k in gal_ids[order[:5]]
        out["identification"] = {"rank1": r1 / len(probes), "rank5": r5 / len(probes),
                                 "gallery_people": len(gal_ids), "probes": len(probes)}
    v = out.get("verification", {})
    log(f"  custom test: acc={v.get('accuracy', 0)*100:.2f}%  TAR@FAR1e-3={v.get('tar@far=0.001', float('nan')):.4f}"
        f"  rank1={out.get('identification', {}).get('rank1', float('nan')):.4f}")
    return out


# --------------------------------------------------------------------------- report
def write_report(results: dict, path_md: str, path_json: str, notes: str = ""):
    import json
    Path(path_json).write_text(json.dumps(results, indent=2), encoding="utf-8")
    sets = sorted({s for r in results.values() for s in r.get("public", {})})
    lines = ["# Face model accuracy report", "", notes, ""]
    if sets:
        lines += ["## Public benchmarks (10-fold verification accuracy %)", "",
                  "| Model | " + " | ".join(sets) + " |", "|---|" + "---|" * len(sets)]
        for m, r in results.items():
            lines.append(f"| {m} | " + " | ".join(
                f"{r['public'][s]['accuracy']*100:.2f}" if s in r.get("public", {}) else "-" for s in sets) + " |")
        lines.append("")
    if any("custom" in r and r["custom"] for r in results.values()):
        lines += ["## Your own test split (people never seen in training)", "",
                  "| Model | Accuracy % | AUC | TAR@FAR=1e-3 | TAR@FAR=1e-4 | Rank-1 % | Rank-5 % |",
                  "|---|---|---|---|---|---|---|"]
        for m, r in results.items():
            c = r.get("custom") or {}
            v, idn = c.get("verification", {}), c.get("identification", {})
            f = lambda d, k, mul=1, nd=2: f"{d[k]*mul:.{nd}f}" if k in d else "-"
            lines.append(f"| {m} | {f(v,'accuracy',100)} | {f(v,'auc',1,4)} | {f(v,'tar@far=0.001',1,4)} | "
                         f"{f(v,'tar@far=0.0001',1,4)} | {f(idn,'rank1',100)} | {f(idn,'rank5',100)} |")
    Path(path_md).write_text("\n".join(lines) + "\n", encoding="utf-8")
