"""Event index: every face in an event's photos, its faceprint, quality, people group and the event's own
calibrated thresholds. Only faceprints and box coordinates are stored - no face crops, no selfies."""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import torch

from facetrain.detect import imread_any

from .config import PipeConfig
from .faces import extract, matchable, quality

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}


@dataclass
class EventIndex:
    photos: list
    face_photo: np.ndarray          # (n,) photo index of each face
    boxes: np.ndarray               # (n,4) x,y,w,h in original pixels
    emb: np.ndarray                 # (n,512) normalised faceprints
    norm: np.ndarray
    quality: np.ndarray
    matchable: np.ndarray
    attrs: dict                     # size, blur, bright, frontal, det arrays
    group: np.ndarray = None        # (n,) people group inside the event, -1 = none
    th: dict = field(default_factory=dict)
    model_tag: str = ""

    def save(self, out: str | Path):
        out = Path(out); out.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out / "index.npz", face_photo=self.face_photo, boxes=self.boxes, emb=self.emb,
                            norm=self.norm, quality=self.quality, matchable=self.matchable, group=self.group,
                            **{f"a_{k}": v for k, v in self.attrs.items()})
        (out / "index.json").write_text(json.dumps({"photos": self.photos, "th": self.th,
                                                    "model_tag": self.model_tag}, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, out: str | Path) -> "EventIndex":
        out = Path(out)
        z = np.load(out / "index.npz")
        meta = json.loads((out / "index.json").read_text(encoding="utf-8"))
        attrs = {k[2:]: z[k] for k in z.files if k.startswith("a_")}
        return cls(meta["photos"], z["face_photo"], z["boxes"], z["emb"], z["norm"], z["quality"], z["matchable"],
                   attrs, z["group"], meta["th"], meta.get("model_tag", ""))


# --------------------------------------------------------------------------- calibration
def same_photo_sims(E: np.ndarray, face_photo: np.ndarray) -> np.ndarray:
    order = np.argsort(face_photo, kind="stable")
    fp = face_photo[order]
    cuts = np.flatnonzero(np.diff(fp)) + 1
    sims = []
    for idx in np.split(order, cuts):
        if len(idx) > 1:
            S = E[idx] @ E[idx].T
            v = S[np.triu_indices(len(idx), 1)]
            sims.append(v[v < 0.98])   # >0.98 = the same face detected twice, not two people
    return np.concatenate(sims) if sims else np.zeros(0)


def calibrate(E: np.ndarray, face_photo: np.ndarray, ok: np.ndarray, cfg: PipeConfig, pooled: dict | None = None) -> dict:
    """Faces in the same photo are always different people, so their similarities show this event's
    'different person' level (camera, light, model). Thresholds sit above it."""
    sims = same_photo_sims(E[ok], face_photo[ok])
    n = len(sims)
    if n >= 20000:
        sure = float(np.percentile(sims, cfg.sure_quantile)) + cfg.sure_margin
        maybe = float(np.percentile(sims, cfg.maybe_quantile))
        src = f"this event ({n} same-photo pairs)"
    elif n >= cfg.min_pairs:   # too few pairs for a 99.99% estimate: 99.9% plus a safety margin
        p999 = float(np.percentile(sims, cfg.maybe_quantile))
        sure, maybe, src = p999 + cfg.sure_margin + 0.04, p999, f"this event, small ({n} pairs)"
    else:
        sure = (pooled or {}).get("sure", cfg.fallback_sure)
        maybe = (pooled or {}).get("maybe", cfg.fallback_maybe)
        src = "pooled defaults (too few group photos)"
    if pooled:   # a small event may only be stricter than the pooled level, never looser
        sure, maybe = max(sure, pooled.get("sure", sure)), max(maybe, pooled.get("maybe", maybe))
    return {"sure": sure, "maybe": maybe, "pairs": int(n), "source": src}


# --------------------------------------------------------------------------- grouping
def group_faces(E: np.ndarray, face_photo: np.ndarray, ok: np.ndarray, link: float, k: int = 10) -> np.ndarray:
    """People groups: mutual nearest neighbours above `link`, merged strongest-first; two groups never merge
    if they contain faces from the same photo (one person can't appear twice in a photo)."""
    n = len(E)
    group = np.full(n, -1)
    idx = np.flatnonzero(ok)
    if len(idx) < 2:
        return group
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    X = torch.from_numpy(E[idx]).to(dev)
    kk = min(k, len(idx) - 1)
    nn_i = np.zeros((len(idx), kk), np.int64); nn_s = np.zeros((len(idx), kk), np.float32)
    for s in range(0, len(idx), 4096):
        S = X[s:s + 4096] @ X.T
        S[torch.arange(S.shape[0]), torch.arange(s, s + S.shape[0])] = -2
        v, j = S.topk(kk, dim=1)
        nn_i[s:s + 4096], nn_s[s:s + 4096] = j.cpu().numpy(), v.cpu().numpy()
    nbr = [set(r) for r in nn_i]
    edges = [(nn_s[a, t], a, b) for a in range(len(idx)) for t, b in enumerate(nn_i[a])
             if a < b and nn_s[a, t] >= link and a in nbr[b]]
    edges.sort(reverse=True)
    parent = list(range(len(idx)))
    photos = [{int(face_photo[i])} for i in idx]

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for _, a, b in edges:
        ra, rb = find(a), find(b)
        if ra == rb or photos[ra] & photos[rb]:
            continue
        if len(photos[ra]) < len(photos[rb]):
            ra, rb = rb, ra
        parent[rb] = ra
        photos[ra] |= photos[rb]
    roots = np.array([find(a) for a in range(len(idx))])
    _, lab = np.unique(roots, return_inverse=True)
    sizes = np.bincount(lab)
    group[idx] = np.where(sizes[lab] > 1, lab, -1)
    return group


# --------------------------------------------------------------------------- build
def build_index(photos: list[str], cfg: PipeConfig, finder, embedder, threads: int = 6, log=print,
                pooled: dict | None = None) -> EventIndex:
    photos = [str(p) for p in photos]
    rows, crops, face_photo = [], [], []
    lock = threading.Lock()
    t0 = time.time()

    def work(i_p):
        i, p = i_p
        img = imread_any(p)
        if img is None:
            return i, []
        return i, extract(img, finder(img), cfg)

    with ThreadPoolExecutor(threads) as pool:
        for done, (i, faces) in enumerate(pool.map(work, enumerate(photos)), 1):
            with lock:
                for f in faces:
                    crops.append(f.pop("crop")); rows.append(f); face_photo.append(i)
            if done % 100 == 0:
                log(f"  indexed {done}/{len(photos)} photos, {len(rows)} faces ({done / (time.time() - t0):.1f} photos/s)")
    E, N = embedder(crops)
    del crops
    q = quality(rows, N)
    ok = matchable(rows, q, cfg)
    fp = np.array(face_photo, np.int64)
    th = calibrate(E, fp, ok, cfg, pooled)
    group = group_faces(E, fp, ok, max(th["sure"] + cfg.group_margin, cfg.group_link_min), cfg.group_k)
    attrs = {k: np.array([r[k] for r in rows], np.float32) for k in ("size", "blur", "bright", "frontal", "det")}
    boxes = np.array([r["box"] for r in rows], np.float32).reshape(-1, 4)
    idx = EventIndex(photos, fp, boxes, E, N, q, ok, attrs, group, th, embedder.tag)
    log(f"  event indexed: {len(photos)} photos, {len(rows)} faces ({int(ok.sum())} matchable), "
        f"{len(set(group[group >= 0]))} people groups; thresholds sure={th['sure']:.3f} maybe={th['maybe']:.3f} "
        f"[{th['source']}]")
    return idx


def list_photos(folder: str | Path) -> list[str]:
    return sorted(str(p) for p in Path(folder).rglob("*") if p.suffix.lower() in IMG_EXT and p.is_file())
