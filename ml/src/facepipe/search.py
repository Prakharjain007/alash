"""Guest search: selfies (+ "this is me" confirmations) -> two result tiers.

Scoring per face (all cosine similarities of mirror-averaged faceprints):
  own    = best match to any query faceprint (each selfie, each confirmed face)
  mean   = match to the averaged query (several selfies cover several angles)
  group  = match of the face's people group (centroid) - finds dark / side-angle shots through clearer
           photos of the same person in the event
  score  = max(own, mean, group)
Tiers: "Your photos" = a matchable face with score >= sure threshold
       "Maybe you"   = score >= maybe threshold, or a small/blurry face above the sure threshold
Selfies are only used in memory; nothing about them is stored.
"""
from __future__ import annotations

import numpy as np

from facetrain.detect import imread_any

from .config import PipeConfig
from .faces import extract


def _norm(x: np.ndarray) -> np.ndarray:
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-9)


def selfie_faceprints(paths: list[str], finder, embedder, cfg: PipeConfig, log=print) -> np.ndarray:
    crops = []
    for p in paths[: cfg.max_selfies]:
        img = imread_any(p)
        faces = extract(img, finder(img), cfg) if img is not None else []
        if not faces:
            log(f"  selfie {len(crops) + 1}: no usable face found - skipped")
            continue
        f = max(faces, key=lambda r: r["size"])
        if f["size"] < 80 or f["blur"] < cfg.min_blur * 2:
            log(f"  selfie {len(crops) + 1}: face is small or blurry (size {f['size']:.0f}px) - results may be weaker")
        crops.append(f["crop"])
    E, _ = embedder(crops)
    return E


def group_centroids(emb: np.ndarray, group: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ids = np.unique(group[group >= 0])
    if len(ids) == 0:
        return ids, np.zeros((0, emb.shape[1]), np.float32)
    C = np.stack([emb[group == g].mean(0) for g in ids])
    return ids, _norm(C).astype(np.float32)


def score_faces(emb, group, Q, cfg: PipeConfig, centroids=None, gate: float | None = None) -> np.ndarray:
    S = emb @ Q.T
    s = S.max(1)
    if cfg.use_mean_query and len(Q) > 1:
        s = np.maximum(s, emb @ _norm(Q.mean(0)))
    if cfg.use_group_boost and group is not None:
        ids, C = centroids if centroids is not None else group_centroids(emb, group)
        if len(ids):
            gs = (C @ Q.T).max(1)
            pos = np.searchsorted(ids, group.clip(min=0))
            boost = np.where(group >= 0, gs[np.clip(pos, 0, len(ids) - 1)], -1.0)
            if gate is not None:   # the group can only promote faces that already look like the guest
                boost = np.where(s >= gate, boost, -1.0)
            s = np.maximum(s, boost)
    return s


def search(emb, face_photo, ok, group, th: dict, Q: np.ndarray, cfg: PipeConfig,
           confirmed_photos=(), centroids=None) -> dict:
    """-> {"sure": [(photo, score)], "maybe": [...], "face_scores": array}."""
    Q = np.asarray(Q, np.float32)
    if len(confirmed_photos):   # "this is me": add the guest's face in each confirmed photo to the query
        s0 = score_faces(emb, group, Q, cfg, centroids, th["maybe"])
        extra = []
        for p in confirmed_photos:
            m = np.flatnonzero(face_photo == p)
            if len(m):
                extra.append(emb[m[np.argmax(s0[m])]])
        if extra:
            Q = np.concatenate([Q, np.stack(extra)])
    s = score_faces(emb, group, Q, cfg, centroids, th["maybe"])
    sure_f = ok & (s >= th["sure"])
    maybe_f = ~sure_f & ((s >= th["maybe"]) | (~ok & (s >= th["sure"])))
    sure_p, maybe_p = {}, {}
    for i in np.flatnonzero(sure_f):
        p = int(face_photo[i]); sure_p[p] = max(sure_p.get(p, -1.0), float(s[i]))
    for i in np.flatnonzero(maybe_f):
        p = int(face_photo[i])
        if p not in sure_p:   # a photo already in "Your photos" is not repeated under "Maybe you"
            maybe_p[p] = max(maybe_p.get(p, -1.0), float(s[i]))
    out = {"sure": list(sure_p.items()), "maybe": list(maybe_p.items())}
    for t in out:
        out[t].sort(key=lambda x: -x[1])
    out["face_scores"] = s
    return out
