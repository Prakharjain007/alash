"""FaceFinder: the benchmark-winning detector setup, on GPU or CPU.

  1. full pass on a work copy (long side 2048)            -> normal and large faces
  2. full-resolution tiles, keeping only small faces       -> back-row faces keep all their pixels
  3. both passes again on the mirrored photo
  4. weighted box fusion: overlapping detections are averaged (boxes and landmarks, weighted by
     score), the fused score is the best one
Measured in the benchmark session (WIDER, 1,000 test images): AP 79.7% -> 81.3%, large faces 92.6 -> 93.9,
matchable faces (>=40 px) 90.0 -> 91.2. On 24 MP originals the full-resolution tiles add more for back rows.
"""
from __future__ import annotations

import numpy as np

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from facetrain.detect import Face, FaceDetector  # noqa: E402

from .config import PipeConfig  # noqa: E402

FLIP_ORDER = [1, 0, 2, 4, 3]  # mirrored image: left/right eyes and mouth corners swap


def _xyxy(r: np.ndarray) -> np.ndarray:
    return np.stack([r[:, 0], r[:, 1], r[:, 0] + r[:, 2], r[:, 1] + r[:, 3]], 1)


def _iou_matrix(a: np.ndarray) -> np.ndarray:
    x1 = np.maximum(a[:, None, 0], a[None, :, 0]); y1 = np.maximum(a[:, None, 1], a[None, :, 1])
    x2 = np.minimum(a[:, None, 2], a[None, :, 2]); y2 = np.minimum(a[:, None, 3], a[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    return inter / (area[:, None] + area[None, :] - inter + 1e-9)


def fuse(dets: np.ndarray, iou_thr: float) -> np.ndarray:
    """Weighted box fusion on (n,15) rows [x,y,w,h, 10 landmark coords, score]."""
    if len(dets) == 0:
        return dets
    dets = dets[np.argsort(-dets[:, 14])]
    ious = _iou_matrix(_xyxy(dets))
    used = np.zeros(len(dets), bool)
    out = []
    for i in range(len(dets)):
        if used[i]:
            continue
        m = ~used & (ious[i] >= iou_thr)
        used |= m
        w = dets[m, 14] / dets[m, 14].sum()
        row = (dets[m, :14] * w[:, None]).sum(0)
        out.append(np.append(row, dets[m, 14].max()))
    out = np.array(out, np.float32)
    # drop partial-face boxes (a tile edge cut the face) lying mostly inside a better box
    b = _xyxy(out)
    keep = np.ones(len(out), bool)
    for i in range(len(out)):
        if keep[i]:
            iw = np.clip(np.minimum(b[i, 2], b[:, 2]) - np.maximum(b[i, 0], b[:, 0]), 0, None)
            ih = np.clip(np.minimum(b[i, 3], b[:, 3]) - np.maximum(b[i, 1], b[:, 1]), 0, None)
            inside = iw * ih / np.maximum((b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]), 1e-9) >= 0.6
            inside[: i + 1] = False
            keep &= ~inside
    return out[keep]


class FaceFinder:
    def __init__(self, cfg: PipeConfig):
        self.cfg = cfg
        dev = cfg.resolved_device()
        kw = dict(score_thr=cfg.det_score, global_max_side=cfg.work_side, tile=cfg.tile,
                  overlap=cfg.tile_overlap, min_face=cfg.min_face_px)
        if dev.startswith("cuda"):
            from facetrain.detect_gpu import GpuFaceDetector
            self.det = GpuFaceDetector(cfg.detector_model, batch=4, **kw)
        else:
            self.det = FaceDetector(cfg.detector_model, **kw)
        self.device = dev

    def _passes(self, img: np.ndarray) -> np.ndarray:
        H, W = img.shape[:2]
        f = min(1.0, self.cfg.work_side / max(H, W))
        small = self.cfg.tile_small_px / f            # "small at work size" in original pixels
        return self.det.raw(img, use_tiles=True, small=small)

    def __call__(self, img: np.ndarray) -> list[Face]:
        parts = [self._passes(img)]
        if self.cfg.mirror:
            W = img.shape[1]
            m = self._passes(np.ascontiguousarray(img[:, ::-1])).copy()
            if len(m):
                m[:, 0] = W - m[:, 0] - m[:, 2]
                lm = m[:, 4:14].reshape(-1, 5, 2)
                lm[..., 0] = W - lm[..., 0]
                m[:, 4:14] = lm[:, FLIP_ORDER].reshape(-1, 10)
            parts.append(m)
        allf = np.concatenate([p for p in parts if len(p)], 0) if any(len(p) for p in parts) else np.zeros((0, 15))
        allf = allf[allf[:, 14] >= self.cfg.det_score]
        fused = fuse(allf, self.cfg.fuse_iou)
        faces = [Face(box=r[:4].copy(), landmarks=r[4:14].reshape(5, 2).copy(), score=float(r[14])) for r in fused]
        return [f for f in faces if f.size >= self.cfg.min_face_px]
