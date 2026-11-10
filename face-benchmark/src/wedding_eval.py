"""Before/after detector accuracy on real wedding photos, using automatic ("silver") labels.

Privacy: photos are read locally only; the script prints numbers only and writes no
images. Weddings are named W01, W02... (folder mapping lives in data/weddings.json).

Teachers (run once per photo, cached as box coordinates in results/wedding_cache/):
  R  RetinaFace-R34 : 2048 px full pass + native-resolution 1280 px tiles
  S  SCRFD-500M     : 640 px overview + 2048 px work copy + native-resolution 640 px tiles
  Y  FaceFinder     : YuNet, 2048 px + native tiles, mirrored, fused
Label sets
  2-of-3     : a face = boxes from >= 2 of the 3 teachers agree (IoU >= 0.4, score >= 0.5)
  R+S only   : a face = RetinaFace AND SCRFD agree. No YuNet involved, so it does not favour
               the YuNet-based pipelines being tested (the fairer test).
  A face only one teacher is confident about (score >= 0.5) is "unsure" and ignored when scoring;
  low-score teacher boxes are dropped (otherwise junk detections would go unpunished).
Tested: old A (YuNet@2048), old A+ (YuNet@2048 + native tiles), new FaceFinder.

usage: python src/wedding_eval.py --per 150         (random photos per wedding)
"""
from __future__ import annotations

import argparse
import json
import pickle
import random
import time

import cv2
import numpy as np
from tqdm import tqdm

from eval_detection import average_precision, iou, match
from improve_detection import recall_at_precision
from pipeline import ROOT, FaceFinder, RetinaFace, YuNet, YuNetTiled, nms
from tune_detector import SCRFD500

CACHE = ROOT / "results" / "wedding_cache"
BUCKETS = {"all >=16px": (16, 1e9), "back-row 16-32px": (16, 32), "small 32-64px": (32, 64),
           "medium 64-128px": (64, 128), "large >128px": (128, 1e9), "matchable >=24px": (24, 1e9)}


class RetinaTiled(RetinaFace):
    def __call__(self, img):
        f = min(1.0, 2048 / max(img.shape[:2]))
        work = img if f == 1 else cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        b, s, _ = super().__call__(work); bs, ss = [b / f], [s]
        H, W = img.shape[:2]; T, O = 1280, 200
        for y0 in range(0, max(H - O, 1), T - O):
            for x0 in range(0, max(W - O, 1), T - O):
                tb, ts, _ = super().__call__(img[y0:y0 + T, x0:x0 + T])
                k = (tb[:, 3] - tb[:, 1]) * f < 64
                bs.append(tb[k] + [x0, y0, x0, y0]); ss.append(ts[k])
        b, s = np.concatenate(bs), np.concatenate(ss); k = nms(b, s, 0.4)
        return b[k], s[k]


def scrfd_multi(sc, img):
    L = max(img.shape[:2]); bs, ss = [], []
    for scale in (640 / L, min(1.0, 2048 / L), 1.0):
        b, s = sc(img, scale)
        bs.append(b); ss.append(s)
    b, s = np.concatenate(bs), np.concatenate(ss); k = nms(b, s, 0.4)
    return b[k], s[k]


def silver(teachers: dict, need: set | None, pos=0.5, low=0.5, thr=0.4):
    """Cluster teacher boxes; return gt rows [x1,y1,x2,y2,ignore]."""
    b = np.concatenate([t[0] for t in teachers.values()])
    s = np.concatenate([t[1] for t in teachers.values()])
    who = np.concatenate([[k] * len(t[1]) for k, t in teachers.items()])
    keep = s >= low; b, s, who = b[keep], s[keep], who[keep]
    if len(b) == 0:
        return np.zeros((0, 5), np.float32)
    o = np.argsort(-s); b, s, who = b[o], s[o], who[o]
    ious = iou(b, b); used = np.zeros(len(b), bool); rows = []
    for i in range(len(b)):
        if used[i]:
            continue
        m = ~used & (ious[i] >= thr); used |= m
        sure = set(who[m & (s >= pos)])
        ok = need <= sure if need else len(sure) >= 2
        rows.append([*b[m].mean(0), 0 if ok else 1])
    return np.array(rows, np.float32)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=150)
    args = ap.parse_args()
    weddings = json.loads((ROOT / "data" / "weddings.json").read_text())
    CACHE.mkdir(parents=True, exist_ok=True)
    tested = {"A old: YuNet@2048": lambda: YuNet(max_side=2048),
              "A+ old: YuNet@2048 + native tiles": lambda: YuNetTiled(upscale=1.0, tile=1280, overlap=200, max_side=2048),
              "FaceFinder new": lambda: FaceFinder()}
    models = None
    data = {}
    for wid, folder in weddings.items():
        cache = CACHE / f"{wid}.pkl"
        store = pickle.loads(cache.read_bytes()) if cache.exists() else {}
        files = sorted(p for p in __import__("pathlib").Path(folder).rglob("*") if p.suffix.lower() in (".jpg", ".jpeg"))
        random.Random(0).shuffle(files); files = files[: args.per]
        for i, p in enumerate(tqdm(files, desc=wid)):
            key = str(p.relative_to(folder))
            if key in store:
                continue
            if models is None:
                models = {"R": RetinaTiled(), "S": SCRFD500(), "Y": FaceFinder()} | {k: v() for k, v in tested.items()}
            img = cv2.imread(str(p))
            rec = {"mp": img.shape[0] * img.shape[1] / 1e6, "t": {}}
            rec["R"] = models["R"](img); rec["S"] = scrfd_multi(models["S"], img)
            for k in tested:
                t0 = time.perf_counter(); b, s, _ = models[k](img); rec["t"][k] = time.perf_counter() - t0
                rec[k] = (b, s)
            rec["Y"] = rec["FaceFinder new"]
            store[key] = rec
            if i % 10 == 9:
                cache.write_bytes(pickle.dumps(store))
        cache.write_bytes(pickle.dumps(store))
        data[wid] = [store[str(p.relative_to(folder))] for p in files]

    out = {}
    for label_name, need in {"2-of-3 teachers": None, "R+S only (fair)": {"R", "S"}}.items():
        res = {}
        for wid, recs in list(data.items()) + [("ALL", [r for v in data.values() for r in v])]:
            gts = [silver({k: r[k] for k in ("RS" if need else "RSY")}, need) for r in recs]
            row = {"photos": len(recs), "median MP": float(np.median([r["mp"] for r in recs])),
                   "faces (labels)": int(sum((g[:, 4] == 0).sum() for g in gts)),
                   "unsure (ignored)": int(sum((g[:, 4] == 1).sum() for g in gts))}
            for k in tested:
                recsb = {b: [] for b in BUCKETS}; ngt = {b: 0 for b in BUCKETS}
                for r, g in zip(recs, gts):
                    for bk, (lo, hi) in BUCKETS.items():
                        m, c = match(r[k][0], r[k][1], g, lo, hi); recsb[bk] += m; ngt[bk] += c
                row[k] = {"s/photo": float(np.mean([r["t"][k] for r in recs]))}
                for bk in BUCKETS:
                    row[k][f"AP {bk}"] = average_precision(recsb[bk], ngt[bk])[0]
                    row[k][f"R@P95 {bk}"] = recall_at_precision(recsb[bk], ngt[bk], 0.95)
                    row[k][f"faces {bk}"] = ngt[bk]
            res[wid] = row
        out[label_name] = res
    (ROOT / "results" / "wedding_eval.json").write_text(json.dumps(out, indent=2))
    for ln, res in out.items():
        print(f"\n=== labels: {ln}")
        for wid, row in res.items():
            print(f"{wid}: {row['photos']} photos, {row['median MP']:.0f} MP, faces {row['faces (labels)']}, unsure {row['unsure (ignored)']}")
            for k in tested:
                r = row[k]
                print(f"   {k:36s} " + "  ".join(f"{bk.split()[0]} AP {r[f'AP {bk}']*100:.1f}/R95 {r[f'R@P95 {bk}']*100:.1f}" for bk in BUCKETS) + f"  {r['s/photo']:.1f}s")


if __name__ == "__main__":
    main()
