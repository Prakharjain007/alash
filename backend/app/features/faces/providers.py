"""Face engines behind one interface (ADR 0006), selected by FACE_PROVIDER.

- `onnx`: production. **FaceFinder**, the detector chosen in the face benchmark
  (face-benchmark/src/pipeline.py), then quality gate, alignment and faceprints:
    1. YuNet (MIT) full pass on a copy whose long side is `face_work_side` (2048) -> normal and big faces
    2. full pass repeated on the mirrored photo
    3. group shots only (`face_tile_mode` "adaptive": passes 1-2 found >= 6 faces or any face < 64 px
       at work size): tiles of 960 px (160 px overlap) on the ORIGINAL at native resolution (24 MP
       wedding photos), or upscaled 2x for small images; tiles only add faces that are small
       (< 64 px) at work size, so back-row faces keep all their pixels. Tiles are not mirrored
       unless `face_mirror_tiles`. Tiles were ~90% of the compute when every photo was tiled.
    4. weighted box fusion: overlapping boxes and landmarks are averaged by score, best score kept
    5. landmark sanity check, 5-point alignment to 112x112 (ArcFace template)
    6. quality gate: faces under `face_match_px` (24 px), blurry or low quality are stored but can only
       appear under "Maybe you"
    7. faceprints from AuraFace-v1 or the fine-tuned model (Apache-2.0 base), mirror-averaged
  Measured (WIDER, 1,000 images): AP 79.7% -> 81.3%, matchable faces (>=40 px) 90.0% -> 91.2%.
- `mock`: development and tests only (refused in production). Deterministic: each solid-colour
  region of an image is a "face" whose embedding encodes its colour, so tests can control who
  matches whom without real faces.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Protocol

import numpy as np

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError

ARCFACE_TEMPLATE = np.array(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ],
    dtype=np.float32,
)
MIRROR_ORDER = [1, 0, 2, 4, 3]  # left/right eyes and mouth corners swap in a mirrored photo


@dataclass
class DetectedFace:
    box: tuple[float, float, float, float]  # x, y, w, h in source pixels
    score: float
    embedding: np.ndarray  # L2-normalised float32
    quality: float = 1.0  # 0..1: size, sharpness, exposure, detector confidence, pose
    matchable: bool = True  # False = small/blurry: may only appear under "Maybe you"


class FaceEngine(Protocol):
    name: str

    def analyze(self, image_bgr: np.ndarray) -> list[DetectedFace]: ...

    def analyze_selfie(self, image_bgr: np.ndarray) -> list[DetectedFace]: ...


# --- FaceFinder helpers ------------------------------------------------------------------------


def _xyxy(rows: np.ndarray) -> np.ndarray:
    return np.stack([rows[:, 0], rows[:, 1], rows[:, 0] + rows[:, 2], rows[:, 1] + rows[:, 3]], 1)


def _iou_matrix(boxes: np.ndarray) -> np.ndarray:
    x1 = np.maximum(boxes[:, None, 0], boxes[None, :, 0])
    y1 = np.maximum(boxes[:, None, 1], boxes[None, :, 1])
    x2 = np.minimum(boxes[:, None, 2], boxes[None, :, 2])
    y2 = np.minimum(boxes[:, None, 3], boxes[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    return np.asarray(inter / (area[:, None] + area[None, :] - inter + 1e-9))


def fuse_boxes(rows: np.ndarray, iou_thr: float) -> np.ndarray:
    """Weighted box fusion on (n,15) YuNet rows [x, y, w, h, 10 landmark coords, score]."""
    if len(rows) == 0:
        return rows
    rows = rows[np.argsort(-rows[:, 14])]
    ious = _iou_matrix(_xyxy(rows))
    used = np.zeros(len(rows), bool)
    fused = []
    for i in range(len(rows)):
        if used[i]:
            continue
        group = ~used & (ious[i] >= iou_thr)
        used |= group
        weights = rows[group, 14] / rows[group, 14].sum()
        fused.append(np.append((rows[group, :14] * weights[:, None]).sum(0), rows[group, 14].max()))
    return drop_contained(np.array(fused, np.float32))


def drop_contained(rows: np.ndarray, frac: float = 0.6) -> np.ndarray:
    """Removes partial-face boxes (a tile edge cut the face) that lie mostly inside a better box."""
    if len(rows) < 2:
        return rows
    rows = rows[np.argsort(-rows[:, 14])]
    boxes = _xyxy(rows)
    keep = np.ones(len(rows), bool)
    for i in range(len(rows)):
        if not keep[i]:
            continue
        x1 = np.maximum(boxes[i, 0], boxes[:, 0])
        y1 = np.maximum(boxes[i, 1], boxes[:, 1])
        x2 = np.minimum(boxes[i, 2], boxes[:, 2])
        y2 = np.minimum(boxes[i, 3], boxes[:, 3])
        inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
        own = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
        inside = inter / np.maximum(own, 1e-9) >= frac
        inside[: i + 1] = False  # only lower-scoring boxes are dropped
        keep &= ~inside
    return rows[keep]


def landmarks_plausible(lm: np.ndarray, box: np.ndarray) -> bool:
    """Rejects impossible landmark layouts (false detections on decor, extreme distortion)."""
    left_eye, right_eye, nose, mouth_l, mouth_r = lm
    eye_dist = float(np.linalg.norm(right_eye - left_eye))
    if eye_dist < 0.15 * box[2] or eye_dist > 0.8 * box[2]:
        return False
    top = min(left_eye[1], right_eye[1]) - 0.1 * box[3]
    bottom = max(mouth_l[1], mouth_r[1]) + 0.1 * box[3]
    if not top < nose[1] < bottom:
        return False
    return bool(mouth_l[1] > left_eye[1] and mouth_r[1] > right_eye[1])


def frontal_score(lm: np.ndarray) -> float:
    """1.0 = frontal, ~0 = full profile (nose position between the eyes)."""
    eye_w = abs(lm[1][0] - lm[0][0]) + 1e-6
    mid = (lm[0][0] + lm[1][0]) / 2.0
    return float(max(0.0, 1.0 - abs(lm[2][0] - mid) / (eye_w / 2.0)))


@dataclass
class _Cfg:
    work_side: int
    tile: int
    overlap: int
    small: int
    mirror: bool
    fuse_iou: float
    det_score: float
    min_face: int
    match_px: int
    min_blur: float
    min_quality: float
    tile_mode: str = "adaptive"  # adaptive | always | never
    group_faces: int = 6
    trigger_score: float = 0.5
    mirror_tiles: bool = False


def wants_tiles(full_rows: np.ndarray, factor: float, cfg: _Cfg) -> bool:
    """Decides from the full passes (in original pixels) whether the costly tile pass can add faces.

    Tiles only ever add faces smaller than `cfg.small` at work size, so they are worth running on
    group shots (many faces) or when the full pass already sees a small face (back rows, wide stage
    shots). Portraits, couple shots, decor and details skip them.
    """
    if cfg.tile_mode == "always":
        return True
    if cfg.tile_mode == "never":
        return False
    candidates = full_rows[full_rows[:, 14] >= cfg.trigger_score]
    if len(candidates) == 0:
        return False
    candidates = fuse_boxes(candidates, cfg.fuse_iou)
    if len(candidates) >= cfg.group_faces:
        return True
    return bool((np.minimum(candidates[:, 2], candidates[:, 3]) * factor < cfg.small).any())


def unmirror(rows: np.ndarray, width: int) -> np.ndarray:
    """Maps detections on a horizontally mirrored image back to the original image."""
    rows = rows.copy()
    if len(rows):
        rows[:, 0] = width - rows[:, 0] - rows[:, 2]
        lm = rows[:, 4:14].reshape(-1, 5, 2)
        lm[..., 0] = width - lm[..., 0]
        rows[:, 4:14] = lm[:, MIRROR_ORDER].reshape(-1, 10)
    return rows


class OnnxFaceEngine:
    def __init__(self, detector_path: str, embedder_path: str, version: str, cfg: _Cfg) -> None:
        import cv2
        import onnxruntime as ort

        self._cv2 = cv2
        self.name = version
        self.cfg = cfg
        # candidates at 0.3 like the benchmark; the fused score is filtered by cfg.det_score
        self._detector = cv2.FaceDetectorYN.create(detector_path, "", (320, 320), 0.3, 0.3, 5000)
        self._session = ort.InferenceSession(embedder_path, providers=ort.get_available_providers())
        self._input = self._session.get_inputs()[0].name

    # -- detection ---------------------------------------------------------------------------
    def _run(self, img: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(img)
        return np.asarray(faces) if faces is not None else np.zeros((0, 15), np.float32)

    def _tiles(self, img: np.ndarray, scale: float) -> np.ndarray:
        cv2 = self._cv2
        big = (
            img if scale == 1.0 else cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        )
        height, width = big.shape[:2]
        step = self.cfg.tile - self.cfg.overlap
        found = []
        for y0 in range(0, max(height - self.cfg.overlap, 1), step):
            for x0 in range(0, max(width - self.cfg.overlap, 1), step):
                part = self._run(big[y0 : y0 + self.cfg.tile, x0 : x0 + self.cfg.tile]).copy()
                if len(part):
                    part[:, 0] += x0
                    part[:, 1] += y0
                    part[:, 4:14:2] += x0
                    part[:, 5:14:2] += y0
                    found.append(part)
        if not found:
            return np.zeros((0, 15), np.float32)
        rows = np.concatenate(found)
        rows[:, :14] /= scale
        return rows

    def _work_factor(self, img: np.ndarray) -> float:
        return float(min(1.0, self.cfg.work_side / max(img.shape[:2])))

    def _full_pass(self, img: np.ndarray) -> np.ndarray:
        """One pass on the work copy (long side `work_side`), in original pixels."""
        cv2 = self._cv2
        factor = self._work_factor(img)
        work = (
            img
            if factor == 1.0
            else cv2.resize(img, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
        )
        full = self._run(work).copy()
        full[:, :14] /= factor
        return full

    def _small_tiles(self, img: np.ndarray) -> np.ndarray:
        """Native-resolution tiles; keeps only faces small at work size (the full pass has the rest)."""
        factor = self._work_factor(img)
        tiles = self._tiles(img, float(np.clip(2 * factor, 1.0, 2.0)))
        return np.asarray(tiles[np.minimum(tiles[:, 2], tiles[:, 3]) * factor < self.cfg.small])

    def detect(self, img: np.ndarray, *, tiled: bool = True) -> np.ndarray:
        width = img.shape[1]
        parts = [self._full_pass(img)]
        flipped = np.ascontiguousarray(img[:, ::-1]) if self.cfg.mirror else None
        if flipped is not None:
            parts.append(unmirror(self._full_pass(flipped), width))
        if tiled and wants_tiles(np.concatenate(parts), self._work_factor(img), self.cfg):
            parts.append(self._small_tiles(img))
            if flipped is not None and self.cfg.mirror_tiles:
                parts.append(unmirror(self._small_tiles(flipped), width))
        rows = np.concatenate(parts)
        fused = fuse_boxes(rows[rows[:, 14] >= 0.3], self.cfg.fuse_iou)
        if len(fused) == 0:
            return fused
        size = np.minimum(fused[:, 2], fused[:, 3])
        return np.asarray(fused[(fused[:, 14] >= self.cfg.det_score) & (size >= self.cfg.min_face)])

    # -- alignment, quality, faceprints ------------------------------------------------------
    def _align(self, img: np.ndarray, landmarks: np.ndarray) -> np.ndarray:
        cv2 = self._cv2
        matrix, _ = cv2.estimateAffinePartial2D(
            landmarks.astype(np.float32), ARCFACE_TEMPLATE, method=cv2.LMEDS
        )
        if matrix is None:
            matrix = cv2.getAffineTransform(landmarks[:3].astype(np.float32), ARCFACE_TEMPLATE[:3])
        return np.asarray(
            cv2.warpAffine(img, matrix, (112, 112), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        )

    def _quality(self, crop: np.ndarray, size: float, score: float, lm: np.ndarray) -> tuple[float, float]:
        cv2 = self._cv2
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        bright = float(gray[20:100, 20:92].mean())
        q = (
            0.30 * float(np.clip((size - 24) / 96, 0, 1))
            + 0.25 * float(np.clip(np.log1p(blur) / np.log1p(300), 0, 1))
            + 0.15 * float(np.clip(1 - abs(bright - 130) / 110, 0, 1))
            + 0.15 * score
            + 0.15 * frontal_score(lm)
        )
        return q, blur

    def _embed(self, crops: list[np.ndarray], batch_size: int = 32) -> np.ndarray:
        out = []
        for i in range(0, len(crops), batch_size):
            batch = np.stack(crops[i : i + batch_size])[..., ::-1].astype(np.float32)  # BGR -> RGB
            batch = ((batch - 127.5) / 127.5).transpose(0, 3, 1, 2)
            vec = self._session.run(None, {self._input: batch})[0]
            vec = vec + self._session.run(None, {self._input: batch[..., ::-1].copy()})[0]  # mirror
            out.append(vec)
        vectors = np.concatenate(out)
        return np.asarray(vectors / np.linalg.norm(vectors, axis=1, keepdims=True).clip(1e-9))

    def analyze(self, image_bgr: np.ndarray) -> list[DetectedFace]:
        return self._analyze_rows(image_bgr, self.detect(image_bgr))

    def analyze_selfie(self, image_bgr: np.ndarray) -> list[DetectedFace]:
        found = self.detect(image_bgr, tiled=False)
        rows = [r for r in found if landmarks_plausible(r[4:14].reshape(5, 2), r[:4])]
        if rows:
            largest = max(rows, key=lambda row: row[2] * row[3])
            work_scale = min(1.0, self.cfg.work_side / max(image_bgr.shape[:2]))
            # A large, confident selfie face is outside the size range the tile pass adds.
            if min(largest[2:4]) * work_scale >= 2 * self.cfg.small and largest[14] >= 0.85:
                return self._analyze_rows(image_bgr, [largest])
        return self.analyze(image_bgr)

    def _analyze_rows(
        self, image_bgr: np.ndarray, detections: np.ndarray | list[np.ndarray]
    ) -> list[DetectedFace]:
        rows = [r for r in detections if landmarks_plausible(r[4:14].reshape(5, 2), r[:4])]
        if not rows:
            return []
        crops, meta = [], []
        for r in rows:
            lm = r[4:14].reshape(5, 2)
            crop = self._align(image_bgr, lm)
            size = float(min(r[2], r[3]))
            quality, blur = self._quality(crop, size, float(r[14]), lm)
            matchable = (
                size >= self.cfg.match_px and blur >= self.cfg.min_blur and quality >= self.cfg.min_quality
            )
            crops.append(crop)
            meta.append((quality, matchable))
        vectors = self._embed(crops)
        return [
            DetectedFace(
                box=(float(r[0]), float(r[1]), float(r[2]), float(r[3])),
                score=float(r[14]),
                embedding=vectors[i].astype(np.float32),
                quality=round(meta[i][0], 4),
                matchable=meta[i][1],
            )
            for i, r in enumerate(rows)
        ]


class MockFaceEngine:
    """Deterministic stand-in: the image is split into a 2x2 grid; each cell whose colour is
    uniform and not near-white counts as a face, embedded by its colour."""

    name = "mock-v1"

    def analyze_selfie(self, image_bgr: np.ndarray) -> list[DetectedFace]:
        return self.analyze(image_bgr)

    def analyze(self, image_bgr: np.ndarray) -> list[DetectedFace]:
        height, width = image_bgr.shape[:2]
        faces: list[DetectedFace] = []
        for row in range(2):
            for col in range(2):
                y0, x0 = row * height // 2, col * width // 2
                cell = (
                    image_bgr[y0 : y0 + height // 2, x0 : x0 + width // 2].reshape(-1, 3).astype(np.float32)
                )
                mean, spread = cell.mean(axis=0), cell.std(axis=0).max()
                if spread > 12 or mean.min() > 235:
                    continue
                # fine colour bucket (6 per channel) + coarse bucket (2 per channel): the same colour
                # scores 1.0, a near colour (same coarse bucket) about 0.39 ("maybe"), anything else 0.
                fine = [int(min(c, 254.9) // 42.5) for c in mean]
                coarse = [int(c >= 128) for c in mean]
                vector = np.zeros(216 + 8, np.float32)
                vector[fine[0] * 36 + fine[1] * 6 + fine[2]] = 1.0
                vector[216 + coarse[0] * 4 + coarse[1] * 2 + coarse[2]] = 0.8
                vector /= np.linalg.norm(vector)
                faces.append(DetectedFace(box=(x0, y0, width / 2, height / 2), score=0.99, embedding=vector))
        return faces


@lru_cache
def get_engine() -> FaceEngine:
    settings = get_settings()
    if settings.face_provider == "onnx":
        if not (settings.face_detector_model and settings.face_embedder_model):
            raise ServiceUnavailableError("Face matching isn't set up yet.", code="faces_not_configured")
        cfg = _Cfg(
            work_side=settings.face_work_side,
            tile=settings.face_tile,
            overlap=settings.face_tile_overlap,
            small=settings.face_tile_small_px,
            mirror=settings.face_mirror,
            fuse_iou=settings.face_fuse_iou,
            det_score=settings.face_det_score,
            min_face=settings.face_min_size,
            match_px=settings.face_match_px,
            min_blur=settings.face_min_blur,
            min_quality=settings.face_min_quality,
            tile_mode=settings.face_tile_mode,
            group_faces=settings.face_tile_group_faces,
            trigger_score=settings.face_tile_trigger_score,
            mirror_tiles=settings.face_mirror_tiles,
        )
        return OnnxFaceEngine(
            settings.face_detector_model, settings.face_embedder_model, settings.face_model_version, cfg
        )
    return MockFaceEngine()


def decode(data: bytes) -> np.ndarray | None:
    import cv2

    image: Any = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    return image if image is not None else None
