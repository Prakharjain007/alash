"""Weak-spot evaluator on the held-out wedding clients (never used in training). Prints numbers only.

  python eval_pipeline.py --run ..\\runs\\tune-final\\final [--models auraface,<run>\\best.pt]

1. Conditions: TAR at a fixed 1-in-1,000 false-match threshold, split by face size, light, sharpness, angle
   (each pair is put in the bucket of its weaker face).
2. Guest search simulation inside each test event: for every person with >= 4 faces, their best 1-2 faces
   act as selfies and their other faces are targets; everyone else in the event is a distractor.
   Methods: 1 selfie | 2 selfies | + people groups | + "this is me" (guest confirms 3 correct results).
   Reports recall at 99% / 99.5% / 99.9% precision, and the two tiers with the event's own calibrated thresholds.
Labels come from the automatic dataset builder (gold tier), so they cover clear, confident faces best.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facepipe.config import PipeConfig  # noqa: E402
from facepipe.embedder import Embedder  # noqa: E402
from facepipe.event_index import calibrate, group_faces  # noqa: E402
from facepipe.faces import quality  # noqa: E402
from facepipe.search import group_centroids, search, score_faces  # noqa: E402
from facetrain.detect import imread_any  # noqa: E402

ML = Path(__file__).resolve().parents[1]
BUCKETS = {
    "size": [("small 40-64px", 0, 64), ("medium 64-128px", 64, 128), ("large >128px", 128, 1e9)],
    "light": [("dark", 0, 80), ("normal", 80, 180), ("bright", 180, 256)],
    "sharpness": [("soft", 0, 150), ("sharp", 150, 1e12)],
    "angle": [("side (<0.5)", 0, 0.5), ("near-frontal", 0.5, 1.01)],
}
WEAKER = {"size": min, "light": None, "sharpness": min, "angle": min}


def load_test(run: Path):
    split = json.loads((run / "split.json").read_text(encoding="utf-8"))
    src = {}
    with open(run / "manifest.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            src[r["crop"]] = r["source"]
    rows = []
    for it in split["test"]:
        crop, ident = it.rsplit("|", 1)
        fid = Path(src.get(crop, crop)).stem
        rows.append({"crop": crop, "ident": ident, "event": ident.split("::")[-1].split("/")[0], "fid": fid})
    return rows


def load_attrs(ids: set) -> dict:
    out = {}
    for f in (ML / "cache" / "build").glob("*/faces.jsonl"):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                if r.get("id") in ids:
                    out[r["id"]] = r
    return out


def recall_at_precision(scores, labels, precs=(0.99, 0.995, 0.999)):
    o = np.argsort(-scores)
    tp = np.cumsum(labels[o]); n = np.arange(1, len(o) + 1)
    P, R = tp / n, tp / max(labels.sum(), 1)
    return {f"R@P{100 * p:g}": float(R[P >= p].max()) if (P >= p).any() else 0.0 for p in precs}


def bucket_of(kind, a, b):
    if kind == "light":   # the face further from normal light decides
        v = a if abs(a - 130) > abs(b - 130) else b
    else:
        v = WEAKER[kind](a, b)
    for name, lo, hi in BUCKETS[kind]:
        if lo <= v < hi:
            return name
    return None


def conditions(E, att, ident, rng, suspects=frozenset()):
    n = len(E)
    by = defaultdict(list)
    for i, k in enumerate(ident):
        by[k].append(i)
    pos = [(i, j) for v in by.values() for a, i in enumerate(v) for j in v[a + 1:]]
    neg = set()
    while len(neg) < 200_000:
        i, j = rng.randrange(n), rng.randrange(n)
        if ident[i] != ident[j] and (ident[i], ident[j]) not in suspects:
            neg.add((min(i, j), max(i, j)))
    neg = np.array(list(neg)); pos = np.array(pos)
    sn = (E[neg[:, 0]] * E[neg[:, 1]]).sum(1)
    thr = np.sort(sn)[::-1][int(1e-3 * len(sn))]
    sp = (E[pos[:, 0]] * E[pos[:, 1]]).sum(1)
    out = {"all": (float((sp > thr).mean()), len(sp))}
    for kind in BUCKETS:
        for name, *_ in BUCKETS[kind]:
            m = np.array([bucket_of(kind, att[kind][i], att[kind][j]) == name for i, j in pos])
            if m.sum() >= 30:
                out[f"{kind}: {name}"] = (float((sp[m] > thr).mean()), int(m.sum()))
    return out


def split_suspects(E, ident, photos, thr=0.65):
    """Identity pairs that are probably ONE person split in two by the automatic labeller: very similar
    average faces and never together in a photo. Their faces are ignored (neither right nor wrong) when one
    of them is searched. Chosen once with the base model so every model is judged the same way."""
    ids = sorted(set(ident))
    C = np.stack([E[ident == k].mean(0) for k in ids]); C /= np.linalg.norm(C, axis=1, keepdims=True)
    ph = {k: set(np.array(photos)[ident == k]) for k in ids}
    out = set()
    S = C @ C.T
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            if S[a, b] >= thr and not (ph[ids[a]] & ph[ids[b]]):
                out |= {(ids[a], ids[b]), (ids[b], ids[a])}
    return out


def guest_search(E, rows, att, cfg, rng, margins, suspects=frozenset()):
    ev = np.array([r["event"] for r in rows]); ident = np.array([r["ident"] for r in rows])
    photo_ids = {p: k for k, p in enumerate(sorted(set(att["photo"])))}
    fphoto = np.array([photo_ids[p] for p in att["photo"]])
    res = defaultdict(lambda: {"s": [], "y": []})
    tiers = defaultdict(lambda: defaultdict(float))
    cal = {}
    for e in sorted(set(ev)):
        m = np.flatnonzero(ev == e)
        Ee, ide, fpe = E[m], ident[m], fphoto[m]
        ok = np.ones(len(m), bool)
        th = calibrate(Ee, fpe, ok, cfg)
        cal[e] = th
        grp = group_faces(Ee, fpe, ok, max(th["strict"] + cfg.group_margin, cfg.group_link_min), cfg.group_k)
        cents = group_centroids(Ee, grp)
        q = att["quality"][m]
        for person in sorted(set(ide)):
            f = np.flatnonzero(ide == person)
            if len(f) < 4:
                continue
            order = f[np.argsort(-q[f])]
            sel1 = [order[0]]
            sel2 = [order[0]] + [x for x in order[1:] if fpe[x] != fpe[order[0]]][:1]
            for name, sel, use_group, confirm in (("1 selfie", sel1, False, False), ("2 selfies", sel2, False, False),
                                                  ("2 selfies + groups", sel2, True, False),
                                                  ("2 selfies + groups + this-is-me", sel2, True, True)):
                c = PipeConfig(**{**cfg.__dict__, "use_group_boost": use_group})
                s = score_faces(Ee, grp if use_group else None, Ee[sel], c, cents, th["maybe"])
                conf = []
                if confirm:   # the guest taps 3 of their own photos among the top "Your photos" results
                    top = [i for i in np.argsort(-s) if i not in sel and ide[i] == person and s[i] >= th["sure"]][:3]
                    conf = [int(fpe[i]) for i in top]
                    r = search(Ee, fpe, ok, grp if use_group else None, th, Ee[sel], c, conf, cents)
                    s = r["face_scores"]
                keep = np.array([i for i in range(len(m)) if i not in sel and fpe[i] not in {fpe[x] for x in sel}
                                 and (person, ide[i]) not in suspects])
                y = (ide[keep] == person).astype(int)
                res[name]["s"].append(s[keep]); res[name]["y"].append(y)
                for mg in margins:
                    sure = s[keep] >= th["maybe"] + mg
                    tiers[(name, mg)]["tp"] += int((sure & (y == 1)).sum())
                    tiers[(name, mg)]["n"] += int(sure.sum()); tiers[(name, mg)]["t"] += int(y.sum())
    out = {}
    for name, d in res.items():
        out[name] = recall_at_precision(np.concatenate(d["s"]), np.concatenate(d["y"]))
    return out, tiers, cal


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", default=str(ML / "runs" / "tune-final" / "final"))
    p.add_argument("--models", default=None, help="comma list; default: auraface,<run>/best.pt")
    p.add_argument("--out", default=None)
    p.add_argument("--low-light", action="store_true")
    p.add_argument("--split-thr", type=float, default=0.80, help="identity-centroid similarity treated as a label split")
    a = p.parse_args()
    run = Path(a.run)
    models = a.models.split(",") if a.models else ["auraface", str(run / "best.pt")]
    rows = load_test(run)
    att_by = load_attrs({r["fid"] for r in rows})
    rows = [r for r in rows if r["fid"] in att_by]
    print(f"Test faces: {len(rows)} from {len({r['ident'] for r in rows})} people in "
          f"{len({r['event'] for r in rows})} events (held-out clients)")
    crops = [imread_any(r["crop"]) for r in rows]
    att = {"size": np.array([att_by[r["fid"]]["size"] for r in rows]),
           "light": np.array([att_by[r["fid"]]["bright"] for r in rows]),
           "sharpness": np.array([att_by[r["fid"]]["blur"] for r in rows]),
           "angle": np.array([att_by[r["fid"]]["frontal"] for r in rows]),
           "photo": [att_by[r["fid"]]["photo"] for r in rows]}
    ident = [r["ident"] for r in rows]
    cfg = PipeConfig()
    cfg.low_light_tta = a.low_light
    report = {}
    margins = [0.0, 0.06, 0.12, 0.18, 0.24, 0.30]
    suspects = None
    for mdl in models:
        emb = Embedder(cfg, mdl)
        E, N = emb(crops)
        frows = [{"size": s, "blur": b, "bright": l, "det": 1.0} for s, b, l in zip(att["size"], att["sharpness"], att["light"])]
        att["quality"] = quality(frows, N)
        if suspects is None:
            suspects = split_suspects(E, np.array(ident), att["photo"], a.split_thr)
            print(f"Probable label splits (ignored in search): {len(suspects) // 2} identity pairs")
        cond = conditions(E, att, ident, random.Random(0), suspects)
        gs, tiers, cal = guest_search(E, rows, att, cfg, random.Random(0), margins, suspects)
        report[emb.tag] = {"conditions": cond, "search": gs,
                           "tiers": {f"{k[0]} | margin {k[1]:.2f}": {"precision": v["tp"] / max(v["n"], 1),
                                                                    "recall": v["tp"] / max(v["t"], 1)}
                                     for k, v in tiers.items()},
                           "calibration": cal}
        print(f"\n=== {emb.tag} ===")
        print("Conditions (TAR at 1-in-1,000 false matches; pairs):")
        for k, (v, n) in cond.items():
            print(f"  {k:28s} {100 * v:6.1f}%  ({n})")
        print("Guest search (recall at precision):")
        for k, v in gs.items():
            print(f"  {k:34s} " + "  ".join(f"{m} {100 * x:5.1f}%" for m, x in v.items()))
        print("Tiers with calibrated thresholds ('Your photos' = maybe-threshold + margin):")
        for k, v in tiers.items():
            if k[0] in ("2 selfies + groups + this-is-me", "1 selfie"):
                print(f"  {k[0]:34s} margin {k[1]:.2f}: precision {100 * v['tp'] / max(v['n'], 1):5.1f}%  "
                      f"recall {100 * v['tp'] / max(v['t'], 1):5.1f}%")
        print("Calibrated thresholds:", {e: (round(c['maybe'], 3), c['pairs']) for e, c in cal.items()})
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
