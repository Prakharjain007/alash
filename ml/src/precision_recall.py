"""Precision / recall of a model on the public pair sets at two thresholds:
   balanced  = threshold with the best accuracy
   strict    = threshold allowing at most 1 wrong match per 1,000 different-person pairs (privacy-safe)
   python precision_recall.py [auraface | path/to/best.pt]"""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facetrain import evaluate as E  # noqa: E402
from facetrain import models as M  # noqa: E402

ML = Path(__file__).resolve().parents[1]
which = sys.argv[1] if len(sys.argv) > 1 else "auraface"
dev = "cuda" if torch.cuda.is_available() else "cpu"
model = (M.build_backbone("auraface", ML / "models" / "auraface" / "glintr100.onnx") if which == "auraface"
         else M.build_backbone("checkpoint", which)).to(dev)
emb = E.TorchEmbedder(model, dev)


def pr(s, y, t):
    pred = s >= t
    tp = int((pred & (y == 1)).sum()); fp = int((pred & (y == 0)).sum()); fn = int((~pred & (y == 1)).sum())
    p = tp / max(tp + fp, 1); r = tp / max(tp + fn, 1)
    return p, r, 2 * p * r / max(p + r, 1e-9)


print(f"{'set':10s} | {'balanced: precision  recall  F1':34s} | strict (FAR<=1e-3): precision  recall")
for name in E.PUBLIC_SETS:
    a, b, y = E.load_pairs(str(ML / "data" / "eval" / "data"), name)
    s = (emb(a) * emb(b)).sum(1)
    ts = np.linspace(-1, 1, 2001)
    acc = [((s >= t) == y).mean() for t in ts]
    tb = ts[int(np.argmax(acc))]
    neg = np.sort(s[y == 0])[::-1]
    tstrict = neg[max(int(len(neg) * 1e-3) - 1, 0)] + 1e-6
    pb, rb, fb = pr(s, y, tb)
    ps, rs, _ = pr(s, y, tstrict)
    print(f"{name:10s} | {pb*100:6.2f}%   {rb*100:6.2f}%  {fb*100:6.2f}% (t={tb:.2f}) | {ps*100:6.2f}%   {rs*100:6.2f}%  (t={tstrict:.2f})")
