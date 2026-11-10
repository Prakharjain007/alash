"""Face extraction: detect -> landmark sanity -> align -> quality signals."""
from __future__ import annotations

import cv2
import numpy as np

from facetrain.detect import align, blur_score, frontal_score

from .config import PipeConfig


def landmark_ok(lm: np.ndarray, box: np.ndarray) -> bool:
    """Reject impossible landmark layouts (false detections on decor, extreme distortion)."""
    le, re, nose, lm_, rm = lm
    eye_d = np.linalg.norm(re - le)
    if eye_d < 0.15 * box[2] or eye_d > 0.8 * box[2]:
        return False
    if not (min(le[1], re[1]) - 0.1 * box[3] < nose[1] < max(lm_[1], rm[1]) + 0.1 * box[3]):
        return False
    return lm_[1] > le[1] and rm[1] > re[1]


def extract(img: np.ndarray, faces, cfg: PipeConfig) -> list[dict]:
    out = []
    for f in faces:
        if not landmark_ok(f.landmarks, f.box):
            continue
        crop = align(img, f.landmarks)
        g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        out.append({"crop": crop, "box": [float(v) for v in f.box], "det": float(f.score), "size": float(f.size),
                    "blur": blur_score(crop), "bright": float(g[20:100, 20:92].mean()),
                    "frontal": frontal_score(f.landmarks)})
    return out


def quality(rows: list[dict], norms: np.ndarray) -> np.ndarray:
    """0..1 face quality: size, sharpness, exposure, detector confidence and the model's own confidence
    (feature norm, a learned image-quality signal - AdaFace uses the same idea)."""
    if not rows:
        return np.zeros(0)
    size = np.array([r["size"] for r in rows]); blur = np.array([r["blur"] for r in rows])
    bright = np.array([r["bright"] for r in rows]); det = np.array([r["det"] for r in rows])
    s_size = np.clip((size - 24) / 96, 0, 1)
    s_blur = np.clip(np.log1p(blur) / np.log1p(300), 0, 1)
    s_exp = np.clip(1 - np.abs(bright - 130) / 110, 0, 1)
    if len(norms) >= 50:                           # relative to this event's faces
        lo, hi = np.percentile(norms, 5), np.percentile(norms, 95)
    else:
        lo, hi = float(norms.min()), float(norms.max())
    s_norm = np.clip((norms - lo) / max(hi - lo, 1e-6), 0, 1) if len(norms) > 1 else np.ones_like(norms)
    return 0.25 * s_size + 0.2 * s_blur + 0.15 * s_exp + 0.1 * det + 0.3 * s_norm


def matchable(rows: list[dict], q: np.ndarray, cfg: PipeConfig) -> np.ndarray:
    """Faces good enough for "Your photos". The rest can only appear under "Maybe you"."""
    if not rows:
        return np.zeros(0, bool)
    size = np.array([r["size"] for r in rows]); blur = np.array([r["blur"] for r in rows])
    return (size >= cfg.match_px) & (blur >= cfg.min_blur) & (q >= cfg.min_quality)
