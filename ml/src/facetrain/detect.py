"""Face detection (YuNet, MIT licence) with tiling for small faces, plus 5-point alignment.

Big wedding photos (24-45 MP) are scanned twice:
  1. a downscaled global pass for normal-size faces,
  2. overlapping full-resolution tiles for small back-row faces.
Detections are merged with NMS, then each face is aligned to the standard
112x112 ArcFace template so any recognition model can use it.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

# Standard ArcFace 112x112 landmark template (image-left eye, image-right eye, nose, mouth corners).
ARC_TEMPLATE = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]],
    dtype=np.float32,
)


@dataclass
class Face:
    box: np.ndarray        # x, y, w, h in original image pixels
    landmarks: np.ndarray  # (5, 2)
    score: float

    @property
    def size(self) -> float:
        return float(min(self.box[2], self.box[3]))


def imread_any(path: str | Path) -> np.ndarray | None:
    """cv2.imread that works with non-ASCII Windows paths. Returns BGR uint8 or None."""
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return img


class FaceDetector:
    def __init__(
        self,
        model_path: str | Path,
        score_thr: float = 0.6,
        nms_thr: float = 0.3,
        global_max_side: int = 1600,
        tile: int = 1280,
        overlap: float = 0.25,
        min_face: int = 20,
    ):
        self.det = cv2.FaceDetectorYN.create(str(model_path), "", (320, 320), score_thr, nms_thr, 5000)
        self.score_thr = score_thr
        self.nms_thr = nms_thr
        self.global_max_side = global_max_side
        self.tile = tile
        self.overlap = overlap
        self.min_face = min_face

    def _run(self, img: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        self.det.setInputSize((w, h))
        _, faces = self.det.detect(img)
        return faces if faces is not None else np.zeros((0, 15), np.float32)

    def raw(self, img: np.ndarray, use_tiles: bool = True, small: float | None = None) -> np.ndarray:
        """All detections of the global pass + full-resolution tiles before merging (same as the GPU version)."""
        H, W = img.shape[:2]
        found = []
        s = min(1.0, self.global_max_side / max(H, W))
        small_img = cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
        f = self._run(small_img).copy()
        f[:, :14] /= s
        found.append(f)
        if use_tiles and s < 1.0:
            step = max(1, int(self.tile * (1 - self.overlap)))
            ys = list(range(0, max(H - self.tile, 0) + 1, step)) or [0]
            xs = list(range(0, max(W - self.tile, 0) + 1, step)) or [0]
            if ys[-1] + self.tile < H:
                ys.append(H - self.tile)
            if xs[-1] + self.tile < W:
                xs.append(W - self.tile)
            for y in ys:
                for x in xs:
                    t = self._run(img[y:y + self.tile, x:x + self.tile]).copy()
                    if len(t):
                        t[:, 0] += x
                        t[:, 1] += y
                        t[:, 4:14:2] += x
                        t[:, 5:14:2] += y
                        if small is not None:
                            t = t[np.minimum(t[:, 2], t[:, 3]) < small]
                        found.append(t)
        return np.concatenate(found, axis=0)

    def detect(self, img: np.ndarray, use_tiles: bool = True) -> list[Face]:
        H, W = img.shape[:2]
        found = []

        # 1) global pass (downscaled)
        s = min(1.0, self.global_max_side / max(H, W))
        small = cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
        f = self._run(small).copy()
        f[:, :14] /= s
        found.append(f)

        # 2) full-resolution tiles (only worth it when the global pass shrank the image)
        if use_tiles and s < 1.0:
            step = max(1, int(self.tile * (1 - self.overlap)))
            ys = list(range(0, max(H - self.tile, 0) + 1, step)) or [0]
            xs = list(range(0, max(W - self.tile, 0) + 1, step)) or [0]
            if ys[-1] + self.tile < H:
                ys.append(H - self.tile)
            if xs[-1] + self.tile < W:
                xs.append(W - self.tile)
            for y in ys:
                for x in xs:
                    crop = img[y:y + self.tile, x:x + self.tile]
                    t = self._run(crop).copy()
                    if len(t):
                        t[:, 0] += x
                        t[:, 1] += y
                        t[:, 4:14:2] += x
                        t[:, 5:14:2] += y
                        found.append(t)

        allf = np.concatenate(found, axis=0)
        if len(allf) == 0:
            return []
        boxes = allf[:, :4].astype(np.float32).tolist()
        scores = allf[:, 14].astype(np.float32).tolist()
        keep = cv2.dnn.NMSBoxes(boxes, scores, self.score_thr, self.nms_thr)
        keep = np.array(keep).reshape(-1)
        faces = []
        for i in keep:
            r = allf[i]
            face = Face(box=r[:4].copy(), landmarks=r[4:14].reshape(5, 2).copy(), score=float(r[14]))
            if face.size >= self.min_face:
                faces.append(face)
        return faces


def align(img: np.ndarray, landmarks: np.ndarray, size: int = 112) -> np.ndarray:
    """Similarity-transform the face onto the ArcFace template."""
    tmpl = ARC_TEMPLATE * (size / 112.0)
    M, _ = cv2.estimateAffinePartial2D(landmarks.astype(np.float32), tmpl, method=cv2.LMEDS)
    if M is None:
        M = cv2.getAffineTransform(landmarks[:3].astype(np.float32), tmpl[:3])
    return cv2.warpAffine(img, M, (size, size), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def blur_score(aligned_bgr: np.ndarray) -> float:
    """Variance of Laplacian on the aligned crop; low = blurry."""
    g = cv2.cvtColor(aligned_bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def frontal_score(landmarks: np.ndarray) -> float:
    """1.0 = frontal, ~0 = full profile. Based on nose position between the eyes."""
    le, re, nose = landmarks[0], landmarks[1], landmarks[2]
    eye_w = abs(re[0] - le[0]) + 1e-6
    mid = (le[0] + re[0]) / 2.0
    return float(max(0.0, 1.0 - abs(nose[0] - mid) / (eye_w / 2.0)))
