"""Measuring one photo. Runs in worker processes; each worker loads its models once.

The cascade keeps cheap work for every photo and expensive work only where it matters:

1. Decode a 1600 px preview (JPEG draft decode / RAW embedded preview) and save the review copies.
2. Image statistics on a 1024 px grey copy: tile sharpness, motion blur, exposure, noise,
   difference hash and a small colour-layout descriptor (bursts, same moment, clock matching).
3. Faces with YuNet (MIT, 230 KB) on a 640 px copy.
4. Only for faces big enough to judge: MediaPipe Face Landmarker (Apache-2.0) on the face crop for
   eye closure, open mouth (mid-speech), smile and gaze, plus sharpness measured on the eyes.
5. Only for faces big enough to recognise: SFace (Apache-2.0) 128-d embedding for People.
6. Subject, framing and emptiness statistics (cull/quality.py): face or salient-region sharpness,
   motion on the subject, faces cut by the frame edge, horizon tilt, blank frames. No model weights.
"""

from __future__ import annotations

import math
import os
import threading

# MediaPipe / TensorFlow Lite log a banner per worker; keep the console readable.
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from cull import quality
from cull.media import Source, load

VERSION = 4  # 4: JPEG review copies at 1500 px
MODELS = Path(__file__).resolve().parent.parent / "models"
PREVIEW = 1500
THUMB = 360
DETECT = 640
MAX_FACES = 8  # the largest faces carry the decision in group shots
MIN_FACE_JUDGE = 40  # px in the 1500 preview: smaller faces can't show their eyes
MIN_FACE_RECOGNISE = 56

# MediaPipe landmark indices around each eye (subject's left/right).
EYE_LEFT = [33, 133, 159, 145, 160, 144, 158, 153]
EYE_RIGHT = [362, 263, 386, 374, 385, 380, 387, 373]

_models: dict[str, object] = {}
_landmarker_lock = threading.Lock()


def init_worker(threads: int = 1, warm: bool = True) -> None:
    """Per-process model loading. Keep OpenCV single-threaded: parallelism comes from processes.

    MediaPipe is not loaded before the first photo: importing it and building the Face Landmarker is
    most of a worker's start-up time. A background thread loads it while the worker decodes its first
    photos, and `ensure_landmarker` waits for it only when a face big enough to judge turns up.

    Never raises: a worker whose initializer fails is restarted forever by the pool and the scan
    hangs. A model that can't load is skipped (and noted), and analysis carries on without it."""
    cv2.setNumThreads(threads)
    _models.clear()
    _models["problems"] = []
    try:
        _models["yunet"] = cv2.FaceDetectorYN.create(str(MODELS / "yunet.onnx"), "", (DETECT, DETECT), 0.7, 0.3, 50)
    except Exception as exc:
        _models["problems"].append(f"face detector: {exc}")  # type: ignore[attr-defined]
    from cull.engines import current

    engine = current()
    sface = MODELS / "sface.onnx"
    if sface.exists() and engine.sface:
        try:
            _models["sface"] = cv2.FaceRecognizerSF.create(str(sface), "")
        except Exception as exc:
            _models["problems"].append(f"face recognition: {exc}")  # type: ignore[attr-defined]
    task = MODELS / "face_landmarker.task"
    _models["landmarker_wanted"] = task.exists() and engine.mediapipe and os.environ.get("CULL_NO_LANDMARKS") != "1"
    if _models["landmarker_wanted"] and warm:
        threading.Thread(target=ensure_landmarker, name="landmarker-warm-up", daemon=True).start()


def ensure_landmarker() -> bool:
    """Loads the MediaPipe Face Landmarker once per worker; False when it is off or failed to load.
    A failure is noted once and not retried, so one bad install costs one attempt per worker."""
    if "landmarker" in _models:
        return True
    with _landmarker_lock:  # the warm-up thread may be loading it right now
        if "landmarker" in _models:
            return True
        if not _models.pop("landmarker_wanted", False):
            return False
        return _load_landmarker()


def _load_landmarker() -> bool:
    try:
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

        options = FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODELS / "face_landmarker.task")),
            running_mode=RunningMode.IMAGE,
            num_faces=1,
            output_face_blendshapes=True,
            min_face_detection_confidence=0.3,
        )
        _models["landmarker"] = FaceLandmarker.create_from_options(options)
    except Exception as exc:
        _models.setdefault("problems", []).append(f"eye and mouth checks: {exc}")  # type: ignore[attr-defined]
        return False
    return True


# --- image statistics ------------------------------------------------------------------------------


def tile_sharpness(gray: np.ndarray, grid: int = 4) -> tuple[float, float]:
    """(peak, global): the sharpest tiles stand for the subject; a soft background shouldn't count
    against a portrait with shallow depth of field."""
    lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
    h, w = gray.shape
    values = []
    for i in range(grid):
        for j in range(grid):
            tile = lap[i * h // grid:(i + 1) * h // grid, j * w // grid:(j + 1) * w // grid]
            values.append(float(tile.var()))
    values.sort()
    peak = float(np.mean(values[-3:]))  # average of the three sharpest tiles
    return peak, float(lap.var())


def motion_blur(gray: np.ndarray) -> float:
    """Structure-tensor coherence: near 1 when edges all point one way (camera shake / subject
    movement), lower for a normal mix of directions."""
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    jxx, jyy, jxy = float((gx * gx).mean()), float((gy * gy).mean()), float((gx * gy).mean())
    total = jxx + jyy
    if total < 1e-6:
        return 0.0
    return math.sqrt((jxx - jyy) ** 2 + 4 * jxy * jxy) / total


def noise_sigma(gray: np.ndarray) -> float:
    """Immerkaer's fast noise estimate (standard deviation of sensor noise, 0-255 scale)."""
    kernel = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    h, w = gray.shape
    conv = cv2.filter2D(gray.astype(np.float32), -1, kernel)
    return float(np.abs(conv).sum() * math.sqrt(math.pi / 2) / (6 * (w - 2) * (h - 2)))


def dhash(gray: np.ndarray) -> str:
    small = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    bits = np.packbits((small[:, 1:] > small[:, :-1]).flatten())
    return bits.tobytes().hex()


def descriptor(rgb: np.ndarray) -> np.ndarray:
    """208-d layout+colour signature: 8x8 Lab thumbnail plus a hue histogram, L2-normalised.
    Cheap, and good enough to find the same moment across bursts and cameras."""
    lab = cv2.cvtColor(cv2.resize(rgb, (8, 8), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab -= lab.reshape(-1, 3).mean(axis=0)
    hsv = cv2.cvtColor(cv2.resize(rgb, (64, 64), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2HSV)
    mask = (hsv[..., 1] > 40).astype(np.uint8)
    hist = cv2.calcHist([hsv], [0], mask, [16], [0, 180]).flatten()
    hist /= hist.sum() + 1e-6
    vec = np.concatenate([lab.flatten() / 64.0, hist * 4.0]).astype(np.float32)
    return vec / (np.linalg.norm(vec) + 1e-6)


# --- faces --------------------------------------------------------------------------------------------


def _detect(rgb: np.ndarray) -> np.ndarray:
    """YuNet at DETECT px on the long edge; returns rows in `rgb` coordinates (box, 5 landmarks, score).

    The detector runs at the frame's own aspect ratio: a padded square spends a third of its time on
    black bars in a 3:2 frame. Only the small copy is converted to BGR."""
    h, w = rgb.shape[:2]
    scale = DETECT / max(h, w)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    small = cv2.cvtColor(cv2.resize(rgb, size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)
    det = _models["yunet"]
    if _models.get("yunet_size") != size:
        det.setInputSize(size)  # type: ignore[attr-defined]
        _models["yunet_size"] = size
    _, faces = det.detect(small)  # type: ignore[attr-defined]
    if faces is None:
        return np.zeros((0, 15), np.float32)
    faces = faces.copy()
    faces[:, :14] /= scale
    return faces


def _eye_sharpness(crop_gray: np.ndarray, points: np.ndarray) -> float | None:
    values = []
    for idx in (EYE_LEFT, EYE_RIGHT):
        pts = points[idx]
        x0, y0 = pts.min(axis=0)
        x1, y1 = pts.max(axis=0)
        pad = max(4, int((x1 - x0) * 0.35))
        region = crop_gray[max(0, int(y0) - pad): int(y1) + pad, max(0, int(x0) - pad): int(x1) + pad]
        if region.size >= 64:
            values.append(float(cv2.Laplacian(region, cv2.CV_32F).var()))
    return max(values) if values else None


def _expressions(rgb: np.ndarray, box: tuple[int, int, int, int]) -> dict:
    """Landmarks on the face crop: blink, mouth open (speech), smile, gaze, eye sharpness."""
    import mediapipe as mp

    x, y, w, h = box
    side = int(max(w, h) * 1.7)
    cx, cy = x + w // 2, y + h // 2
    x0, y0 = max(0, cx - side // 2), max(0, cy - side // 2)
    crop = rgb[y0: y0 + side, x0: x0 + side]
    if crop.size == 0:
        return {}
    crop = cv2.resize(crop, (256, 256), interpolation=cv2.INTER_LINEAR if crop.shape[0] < 256 else cv2.INTER_AREA)
    result = _models["landmarker"].detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop)))  # type: ignore[attr-defined]
    if not result.face_blendshapes:
        return {}
    shapes = {c.category_name: c.score for c in result.face_blendshapes[0]}
    points = np.array([(p.x * 256, p.y * 256) for p in result.face_landmarks[0]], np.float32)
    gaze = max(shapes.get(k, 0.0) for k in (
        "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight", "eyeLookDownLeft", "eyeLookDownRight"))
    smile = (shapes.get("mouthSmileLeft", 0) + shapes.get("mouthSmileRight", 0)) / 2
    jaw = shapes.get("jawOpen", 0.0)
    return {
        # Both eyes have to close for a blink; a wink or a squint is not a closed-eye frame.
        "blink": min(shapes.get("eyeBlinkLeft", 0.0), shapes.get("eyeBlinkRight", 0.0)),
        # An open jaw without a smile looks like talking or chewing; a laughing mouth is fine.
        "speech": max(0.0, jaw - 0.6 * smile),
        "smile": smile,
        "gaze_away": gaze,
        "sharpness": _eye_sharpness(cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY), points),
    }


def faces_in(rgb: np.ndarray) -> list[dict]:
    rows = _detect(rgb)
    order = np.argsort(-(rows[:, 2] * rows[:, 3])) if len(rows) else []
    bgr: np.ndarray | None = None  # full-size BGR only when a face is big enough to recognise
    out = []
    for i in list(order)[:MAX_FACES]:
        row = rows[i]
        x, y, w, h = (int(round(v)) for v in row[:4])
        size = float(max(w, h))
        face = {"box": [x, y, w, h], "size": size, "confidence": float(row[14])}
        if size >= MIN_FACE_JUDGE and ensure_landmarker():
            face.update(_expressions(rgb, (x, y, w, h)))
        if size >= MIN_FACE_RECOGNISE and "sface" in _models:
            if bgr is None:
                bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            aligned = _models["sface"].alignCrop(bgr, row)  # type: ignore[attr-defined]
            emb = _models["sface"].feature(aligned).flatten()  # type: ignore[attr-defined]
            face["embedding"] = (emb / (np.linalg.norm(emb) + 1e-6)).astype(np.float32)
        out.append(face)
    return out


# --- one photo -------------------------------------------------------------------------------------


def exposure_histogram(gray: np.ndarray, face_boxes: list[list[int]], frame_size: tuple[int, int]) -> dict:
    """Measure luminance clipping and the centre of any prominent face."""
    def distribution(pixels: np.ndarray) -> tuple[float, float, float]:
        hist = cv2.calcHist([pixels], [0], None, [256], [0, 256]).ravel()
        median = float(np.searchsorted(hist.cumsum(), pixels.size / 2))
        return median, float(hist[:6].sum() / pixels.size), float(hist[250:].sum() / pixels.size)

    median, shadows, highlights = distribution(gray)
    result = {"luminance_median": median, "shadows": shadows, "highlights": highlights}
    if face_boxes:
        x, y, w, h = max(face_boxes, key=lambda box: box[2] * box[3])
        if min(w, h) >= 64:
            sx, sy = gray.shape[1] / frame_size[0], gray.shape[0] / frame_size[1]
            face = gray[max(0, int((y + .2 * h) * sy)):int((y + .8 * h) * sy),
                        max(0, int((x + .2 * w) * sx)):int((x + .8 * w) * sx)]
            if face.size:
                mid, dark, bright = distribution(face)
                result.update(subject_median=mid, subject_shadows=dark, subject_highlights=bright)
    return result


def _fit(size: tuple[int, int], limit: int) -> tuple[int, int]:
    """`size` scaled to at most `limit` px on the long edge (never enlarged)."""
    w, h = size
    scale = min(1.0, limit / max(w, h))
    return max(1, round(w * scale)), max(1, round(h * scale))


def _spread(gray: np.ndarray) -> float:
    """2nd to 98th percentile of luminance, read from the histogram (no sort of the pixels)."""
    cum = cv2.calcHist([gray], [0], None, [256], [0, 256]).ravel().cumsum()
    last = gray.size - 1
    low, high = (int(np.searchsorted(cum, q * last, side="right")) for q in (0.02, 0.98))
    return float(high - low)


def analyse(task:tuple[int, str, str | None, str]) -> tuple[int, dict | None, str | None]:
    """Worker entry: (photo_id, path, raw path, cache dir) -> (photo_id, result, error)."""
    photo_id, path, raw, cache = task
    try:
        image, meta = load(Source(Path(path), Path(raw) if raw else None), PREVIEW)
        cache_dir = Path(cache)
        # JPEG review copies: several times faster to encode than WebP, and browsers decode them fast.
        image.save(cache_dir / f"{photo_id}-preview.jpg", "JPEG", quality=84, optimize=False)
        # One resize chain, no copies: preview -> 1024 px working copy -> thumbnail.
        work = image.resize(_fit(image.size, 1024), Image.Resampling.BILINEAR, reducing_gap=2.0)
        thumb = work.resize(_fit(work.size, THUMB), Image.Resampling.BILINEAR, reducing_gap=2.0)
        thumb.save(cache_dir / f"{photo_id}-thumb.jpg", "JPEG", quality=78)

        rgb = np.asarray(image)
        work_rgb = np.asarray(work)
        gray = cv2.cvtColor(work_rgb, cv2.COLOR_RGB2GRAY)
        peak, overall = tile_sharpness(gray)
        mean = float(gray.mean())
        features = {
            "sharpness": peak,
            "sharpness_global": overall,
            "motion": motion_blur(gray),
            "brightness": mean,
            "contrast": _spread(gray),
            "noise": noise_sigma(gray),
        }
        faces = faces_in(rgb) if "yunet" in _models else []
        boxes = [face["box"] for face in faces]
        features.update(exposure_histogram(gray, boxes, image.size))
        features.update(quality.measure(gray, boxes, image.size))  # subject, framing, emptiness
        features["exposure_bias"] = meta.exposure_bias
        return photo_id, {
            "meta": {
                "camera": meta.camera,
                "camera_model": meta.camera_model,
                "lens": meta.lens,
                "iso": meta.iso,
                "exposure": meta.exposure,
                "width": meta.width,
                "height": meta.height,
                "captured": meta.captured,
                "time_source": meta.extra.get("time_source", "exif"),
            },
            "features": features,
            "dhash": dhash(gray),
            "descriptor": descriptor(work_rgb),
            "faces": faces,
        }, None
    except Exception as exc:  # one bad file must not stop the event
        return photo_id, None, f"{type(exc).__name__}: {exc}"[:300]
