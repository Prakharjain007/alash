"""Shared face pipeline pieces for the benchmark.

Approach A  : YuNet (MIT)            -> align -> AuraFace glintr100 (Apache-2.0)
Approach A+ : YuNet + 2x tiled pass  -> align -> AuraFace
Approach B  : RetinaFace-R34 (MIT code, WIDER-trained weights = grey area) -> align -> AuraFace

Every detector returns (boxes[N,4] as x1,y1,x2,y2, scores[N], landmarks[N,5,2]).
Landmark order is the ArcFace order: image-left eye, image-right eye, nose,
image-left mouth corner, image-right mouth corner.
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
THREADS = int(os.environ.get("BENCH_THREADS", "0"))  # 0 = onnxruntime default (all cores)


def _session(path: Path) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.log_severity_level = 3  # AuraFace declares batch=1 output but batches fine; hide that warning
    if THREADS:
        opts.intra_op_num_threads = THREADS
    return ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])


def nms(boxes: np.ndarray, scores: np.ndarray, thr: float) -> np.ndarray:
    if len(boxes) == 0:
        return np.zeros(0, dtype=int)
    idx = cv2.dnn.NMSBoxes(
        [[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in boxes],
        scores.astype(float).tolist(), 0.0, thr, top_k=5000,
    )
    return np.array(idx, dtype=int).reshape(-1)


# --------------------------------------------------------------------------- YuNet
class YuNet:
    name = "YuNet"

    def __init__(self, score_thr: float = 0.3, nms_thr: float = 0.3, max_side: int = 0):
        self.det = cv2.FaceDetectorYN.create(
            str(MODELS / "yunet_2023mar.onnx"), "", (320, 320), score_thr, nms_thr, 5000
        )
        self.max_side = max_side  # 0 = run at the size given

    def _run_scaled(self, img: np.ndarray):
        if not self.max_side or max(img.shape[:2]) <= self.max_side:
            return self._run(img)
        s = self.max_side / max(img.shape[:2])
        b, sc, l = self._run(cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))
        return b / s, sc, l / s

    def _run(self, img: np.ndarray):
        h, w = img.shape[:2]
        self.det.setInputSize((w, h))
        _, faces = self.det.detect(img)
        if faces is None or len(faces) == 0:
            return np.zeros((0, 4)), np.zeros(0), np.zeros((0, 5, 2))
        boxes = faces[:, :4].copy()
        boxes[:, 2:] += boxes[:, :2]
        return boxes, faces[:, 14].copy(), faces[:, 4:14].reshape(-1, 5, 2).copy()

    def __call__(self, img: np.ndarray):
        return self._run_scaled(img)


class YuNetTiled(YuNet):
    """Full-image pass + an upscaled tiled pass so tiny (back-row) faces get detected.

    For a 24 MP wedding original the same idea is: run on tiles at native resolution
    instead of on one downscaled image.
    """
    name = "YuNet+tiles"

    def __init__(self, upscale: float = 2.0, tile: int = 960, overlap: int = 160, **kw):
        super().__init__(**kw)
        self.upscale, self.tile, self.overlap = upscale, tile, overlap

    def __call__(self, img: np.ndarray):
        out_b, out_s, out_l = [], [], []
        b, s, l = self._run_scaled(img)
        out_b.append(b); out_s.append(s); out_l.append(l)

        big = img if self.upscale == 1 else cv2.resize(
            img, None, fx=self.upscale, fy=self.upscale, interpolation=cv2.INTER_LINEAR)
        H, W = big.shape[:2]
        step = self.tile - self.overlap
        for y0 in range(0, max(H - self.overlap, 1), step):
            for x0 in range(0, max(W - self.overlap, 1), step):
                crop = big[y0:y0 + self.tile, x0:x0 + self.tile]
                b, s, l = self._run(crop)
                if len(b) == 0:
                    continue
                b = (b + [x0, y0, x0, y0]) / self.upscale
                l = (l + [x0, y0]) / self.upscale
                # Big faces are handled by the full pass; keep tiles for small ones only.
                keep = (b[:, 3] - b[:, 1]) < 64
                out_b.append(b[keep]); out_s.append(s[keep]); out_l.append(l[keep])

        boxes, scores, lms = np.concatenate(out_b), np.concatenate(out_s), np.concatenate(out_l)
        keep = nms(boxes, scores, 0.3)
        return boxes[keep], scores[keep], lms[keep]


# ------------------------------------------------------- recommended face finder
def _unflip(b: np.ndarray, l: np.ndarray, W: int):
    """Map detections on a mirrored image back; swap left/right landmarks."""
    b = b.copy(); b[:, [0, 2]] = W - b[:, [2, 0]]
    l = l.copy(); l[..., 0] = W - l[..., 0]
    return b, l[:, [1, 0, 2, 4, 3]]


def _box_iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ix1 = np.maximum(a[:, None, 0], b[None, :, 0]); iy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix2 = np.minimum(a[:, None, 2], b[None, :, 2]); iy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area = lambda r: (r[:, 2] - r[:, 0]) * (r[:, 3] - r[:, 1])
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def fuse_boxes(parts, iou_thr: float = 0.45):
    """Weighted box fusion (max score): overlapping detections from all passes are
    averaged, weighted by score (boxes AND landmarks); the fused score is the best one."""
    b = np.concatenate([p[0] for p in parts]); s = np.concatenate([p[1] for p in parts])
    l = np.concatenate([p[2] for p in parts])
    if len(b) == 0:
        return b.reshape(0, 4), s, l.reshape(0, 5, 2)
    o = np.argsort(-s); b, s, l = b[o], s[o], l[o]
    ious = _box_iou(b, b); used = np.zeros(len(b), bool)
    ob, os_, ol = [], [], []
    for i in range(len(b)):
        if used[i]:
            continue
        m = ~used & (ious[i] >= iou_thr); used |= m
        w = s[m] / s[m].sum()
        ob.append((b[m] * w[:, None]).sum(0)); ol.append((l[m] * w[:, None, None]).sum(0)); os_.append(s[m].max())
    return np.array(ob), np.array(os_), np.array(ol)


class FaceFinder(YuNet):
    """Recommended detector (benchmark winner among commercially clean options).

    YuNet full pass + small-face tile pass, both repeated on the mirrored image,
    merged with weighted box fusion. Works on any image size:
      - small images (<= work_side): full pass as is, tiles upscaled 2x   (the WIDER setting)
      - 24 MP originals: full pass on a work_side copy (big faces), tiles at NATIVE
        resolution (back-row faces keep all their pixels), tile scale = clip(2*f, 1, 2)
        where f = work_side / long side.
    Tiles only keep faces that are small in the full pass (< `small` px at work size).
    `matchable()` is the quality gate: faces smaller than `min_match_px` in the original
    are too small to match reliably and should only be shown as "Maybe you".
    """
    name = "FaceFinder"

    def __init__(self, work_side: int = 2048, tile: int = 960, overlap: int = 160, small: int = 64,
                 mirror: bool = True, fuse_iou: float = 0.45, min_match_px: int = 24, score_thr: float = 0.3):
        super().__init__(score_thr=score_thr)
        self.work_side, self.tile, self.overlap, self.small = work_side, tile, overlap, small
        self.mirror, self.fuse_iou, self.min_match_px = mirror, fuse_iou, min_match_px

    def _tiles(self, img: np.ndarray, scale: float):
        big = img if scale == 1.0 else cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        H, W = big.shape[:2]; step = self.tile - self.overlap
        bs, ss, ls = [], [], []
        for y0 in range(0, max(H - self.overlap, 1), step):
            for x0 in range(0, max(W - self.overlap, 1), step):
                b, s, l = self._run(big[y0:y0 + self.tile, x0:x0 + self.tile])
                if len(b):
                    bs.append(b + [x0, y0, x0, y0]); ss.append(s); ls.append(l + [x0, y0])
        if not bs:
            return np.zeros((0, 4)), np.zeros(0), np.zeros((0, 5, 2))
        b, s, l = np.concatenate(bs) / scale, np.concatenate(ss), np.concatenate(ls) / scale
        k = nms(b, s, 0.3)
        return b[k], s[k], l[k]

    def _passes(self, img: np.ndarray):
        f = min(1.0, self.work_side / max(img.shape[:2]))
        work = img if f == 1.0 else cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        b, s, l = self._run(work)
        full = (b / f, s, l / f)
        tb, ts, tl = self._tiles(img, float(np.clip(2 * f, 1.0, 2.0)))
        k = (tb[:, 3] - tb[:, 1]) * f < self.small
        return [full, (tb[k], ts[k], tl[k])]

    def __call__(self, img: np.ndarray):
        parts = self._passes(img)
        if self.mirror:
            W = img.shape[1]
            for b, s, l in self._passes(np.ascontiguousarray(img[:, ::-1])):
                ub, ul = _unflip(b, l, W)
                parts.append((ub, s, ul))
        return fuse_boxes(parts, self.fuse_iou)

    def matchable(self, boxes: np.ndarray) -> np.ndarray:
        return (boxes[:, 3] - boxes[:, 1]) >= self.min_match_px


# --------------------------------------------------------------------- RetinaFace
class RetinaFace:
    """RetinaFace ResNet-34 ONNX from yakhyo/retinaface-pytorch (MIT code)."""
    name = "RetinaFace-R34"
    MIN_SIZES = [[16, 32], [64, 128], [256, 512]]
    STEPS = [8, 16, 32]
    VAR = (0.1, 0.2)

    def __init__(self, score_thr: float = 0.3, nms_thr: float = 0.4, max_side: int = 0):
        self.sess = _session(MODELS / "retinaface_r34.onnx")
        self.inp = self.sess.get_inputs()[0].name
        self.score_thr, self.nms_thr, self.max_side = score_thr, nms_thr, max_side
        self._prior_cache: dict = {}

    def _priors(self, h: int, w: int) -> np.ndarray:
        key = (h, w)
        if key not in self._prior_cache:
            out = []
            for k, step in enumerate(self.STEPS):
                fh, fw = int(np.ceil(h / step)), int(np.ceil(w / step))
                jj, ii = np.meshgrid(np.arange(fw), np.arange(fh))
                cx = ((jj + 0.5) * step / w).reshape(-1, 1)
                cy = ((ii + 0.5) * step / h).reshape(-1, 1)
                per = []
                for ms in self.MIN_SIZES[k]:
                    per.append(np.hstack([cx, cy, np.full_like(cx, ms / w), np.full_like(cy, ms / h)]))
                # anchors are ordered (cell, min_size) -> interleave
                out.append(np.stack(per, axis=1).reshape(-1, 4))
            self._prior_cache[key] = np.concatenate(out).astype(np.float32)
        return self._prior_cache[key]

    def __call__(self, img: np.ndarray):
        scale = 1.0
        if self.max_side and max(img.shape[:2]) > self.max_side:
            scale = self.max_side / max(img.shape[:2])
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        h, w = img.shape[:2]
        x = (img.astype(np.float32) - np.array([104, 117, 123], np.float32)).transpose(2, 0, 1)[None]
        loc, conf, lnd = (o[0] for o in self.sess.run(None, {self.inp: x}))
        pri = self._priors(h, w)

        scores = conf[:, 1]
        m = scores > self.score_thr
        loc, lnd, pri, scores = loc[m], lnd[m], pri[m], scores[m]

        cxcy = pri[:, :2] + loc[:, :2] * self.VAR[0] * pri[:, 2:]
        wh = pri[:, 2:] * np.exp(loc[:, 2:] * self.VAR[1])
        boxes = np.hstack([cxcy - wh / 2, cxcy + wh / 2]) * [w, h, w, h]
        lms = (pri[:, None, :2] + lnd.reshape(-1, 5, 2) * self.VAR[0] * pri[:, None, 2:]) * [w, h]

        keep = nms(boxes, scores, self.nms_thr)
        return boxes[keep] / scale, scores[keep], lms[keep] / scale


# ------------------------------------------------------------- align + AuraFace
ARCFACE_DST = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
     [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float32)


def _umeyama(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Similarity transform src->dst (same maths as skimage / insightface norm_crop)."""
    n = src.shape[0]
    mu_s, mu_d = src.mean(0), dst.mean(0)
    s_c, d_c = src - mu_s, dst - mu_d
    A = d_c.T @ s_c / n
    d = np.ones(2)
    if np.linalg.det(A) < 0:
        d[1] = -1
    U, S, Vt = np.linalg.svd(A)
    R = U @ np.diag(d) @ Vt
    scale = (S * d).sum() / s_c.var(0).sum()
    M = np.zeros((2, 3))
    M[:, :2] = scale * R
    M[:, 2] = mu_d - scale * R @ mu_s
    return M


def align(img: np.ndarray, landmarks: np.ndarray, size: int = 112) -> np.ndarray:
    M = _umeyama(landmarks.astype(np.float64), ARCFACE_DST.astype(np.float64) * size / 112)
    return cv2.warpAffine(img, M, (size, size), borderValue=0)


class AuraFace:
    name = "AuraFace"

    def __init__(self):
        self.sess = _session(MODELS / "auraface" / "glintr100.onnx")
        self.inp = self.sess.get_inputs()[0].name

    def embed(self, crops_bgr: list[np.ndarray] | np.ndarray, batch: int = 32) -> np.ndarray:
        out = []
        for i in range(0, len(crops_bgr), batch):
            chunk = np.stack(crops_bgr[i:i + batch])[..., ::-1]  # BGR -> RGB
            x = ((chunk.astype(np.float32) - 127.5) / 127.5).transpose(0, 3, 1, 2)
            out.append(self.sess.run(None, {self.inp: np.ascontiguousarray(x)})[0])
        e = np.concatenate(out)
        return e / np.linalg.norm(e, axis=1, keepdims=True)


DETECTORS = {
    "A_yunet": lambda: YuNet(),
    "A+_yunet_tiles": lambda: YuNetTiled(),
    "A++_facefinder": lambda: FaceFinder(),
    "B_retinaface_r34": lambda: RetinaFace(),
}
