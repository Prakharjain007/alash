"""Shared helpers: photo sampling with neutral ids, the FaceFinder used for pre-annotation, box maths."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from facepipe.config import PipeConfig  # noqa: E402
from facepipe.detector import FaceFinder  # noqa: E402

ML = Path(__file__).resolve().parents[2]
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}
SIZE_BUCKETS = {"all >=16px": (16, 1e9), "back-row 16-32px": (16, 32), "small 32-64px": (32, 64),
                "medium 64-128px": (64, 128), "large >128px": (128, 1e9), "matchable >=24px": (24, 1e9)}


def sample_photos(parents: list[str], per_wedding: int, seed: int = 0) -> list[tuple[str, str]]:
    """-> [(neutral id like W01_0007, path)]; each top-level folder is one wedding (W01, W02...)."""
    rng = random.Random(seed)
    out = []
    weddings = sorted(d for p in parents for d in Path(p).iterdir() if d.is_dir())
    for w, folder in enumerate(weddings, 1):
        photos = sorted(str(q) for q in folder.rglob("*") if q.suffix.lower() in IMG_EXT and q.is_file())
        for k, ph in enumerate(rng.sample(photos, min(per_wedding, len(photos)))):
            out.append((f"W{w:02d}_{k:04d}", ph))
    return out


def finder(score: float = 0.5, mirror: bool = True, device: str = "auto") -> FaceFinder:
    cfg = PipeConfig(det_score=score, mirror=mirror, device=device)
    return FaceFinder(cfg)


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU between xywh boxes a (n,4) and b (m,4)."""
    ax2, ay2 = a[:, 0] + a[:, 2], a[:, 1] + a[:, 3]
    bx2, by2 = b[:, 0] + b[:, 2], b[:, 1] + b[:, 3]
    iw = np.clip(np.minimum(ax2[:, None], bx2[None]) - np.maximum(a[:, None, 0], b[None, :, 0]), 0, None)
    ih = np.clip(np.minimum(ay2[:, None], by2[None]) - np.maximum(a[:, None, 1], b[None, :, 1]), 0, None)
    inter = iw * ih
    return inter / (a[:, 2:].prod(1)[:, None] + b[:, 2:].prod(1)[None] - inter + 1e-9)
