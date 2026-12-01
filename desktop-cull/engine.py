"""Local scoring and burst suggestions. Input files are opened read-only."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import math

import cv2
import numpy as np
from PIL import Image, ImageOps

RASTER = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".webp"}
RAW = {".cr2", ".cr3", ".nef", ".arw", ".raf", ".dng", ".rw2", ".orf", ".pef"}
DETECT_SIZE = 320
MODEL = Path(__file__).resolve().parent / "models" / "yunet.onnx"


def preview(path, size=960):
    if path.suffix.lower() in RAW:
        import io
        import rawpy

        try:
            with rawpy.imread(str(path)) as raw:
                embedded = raw.extract_thumb()
        except rawpy.LibRawError as exc:
            raise OSError(f"Cannot read RAW preview ({type(exc).__name__})") from exc
        if embedded.format == rawpy.ThumbFormat.JPEG:
            source = Image.open(io.BytesIO(embedded.data))
        else:
            source = Image.fromarray(embedded.data)
    else:
        source = Image.open(path)
    with source:
        exif = source.getexif()
        captured = exif.get_ifd(34665).get(36867) or exif.get(36867) or exif.get(306)
        source.draft("RGB", (size, size))
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((size, size), Image.Resampling.LANCZOS)
    try:
        timestamp = datetime.strptime(captured, "%Y:%m:%d %H:%M:%S").timestamp()
    except (ValueError, TypeError, OSError, OverflowError):
        timestamp = path.stat().st_mtime
    return image, timestamp


def fingerprint(gray):
    small = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    return int.from_bytes(np.packbits(small[:, 1:] > small[:, :-1]).tobytes(), "big")


@dataclass
class Photo:
    path: Path
    timestamp: float
    signature: int
    score: float
    focus: float
    clipped: float
    faces: int
    pick: bool = True
    group: int = 0


class Scorer:
    def __init__(self):
        cv2.setNumThreads(1)
        self.detector = cv2.FaceDetectorYN.create(str(MODEL), "", (DETECT_SIZE, DETECT_SIZE), 0.78)

    def analyze(self, path):
        image, timestamp = preview(path, 640)
        rgb = np.asarray(image)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        height, width = gray.shape
        # YuNet receives a fixed shape and preserves preview aspect ratio.
        scale = DETECT_SIZE / max(height, width)
        reduced = cv2.resize(rgb, (max(1, round(width * scale)), max(1, round(height * scale))),
                             interpolation=cv2.INTER_AREA)
        padded = np.zeros((DETECT_SIZE, DETECT_SIZE, 3), dtype=np.uint8)
        padded[:reduced.shape[0], :reduced.shape[1]] = cv2.cvtColor(reduced, cv2.COLOR_RGB2BGR)
        _, detections = self.detector.detect(padded)
        detail = cv2.Laplacian(gray, cv2.CV_32F)
        focus = float(detail.var())
        face_focus = []
        for hit in detections if detections is not None else ():
            x, y, w, h = (round(coordinate / scale) for coordinate in hit[:4])
            crop = detail[max(0, y):min(height, y + h), max(0, x):min(width, x + w)]
            if crop.size >= 32 * 32:
                face_focus.append(float(crop.var()))
        clipped = float(np.mean((gray <= 4) | (gray >= 251)))
        scene_score = math.log1p(focus)
        if face_focus:
            scene_score = 0.35 * scene_score + 0.65 * math.log1p(float(np.median(face_focus)))
        return Photo(path, timestamp, fingerprint(gray), scene_score - 2 * clipped,
                     focus, clipped, len(face_focus))


def group_bursts(photos, seconds=3, distance=7):
    """Compare with the first frame of a burst to avoid transitive drift."""
    result = sorted(photos, key=lambda photo: (photo.timestamp, str(photo.path)))
    burst = []
    group = 0
    for photo in result:
        if not burst or (
            photo.timestamp - burst[0].timestamp > seconds
            or (photo.signature ^ burst[0].signature).bit_count() > distance
        ):
            if burst:
                max(burst, key=lambda item: item.score).pick = True
            group += 1
            burst = []
        photo.pick = False
        photo.group = group
        burst.append(photo)
    if burst:
        max(burst, key=lambda item: item.score).pick = True
    return result


def scan(folder, progress, cancelled, profile="Balanced"):
    settings = {"Conservative": (2, 4), "Balanced": (3, 7), "Aggressive": (5, 10)}
    files = sorted(path for path in folder.rglob("*")
                   if path.is_file() and not path.is_symlink() and path.suffix.lower() in RASTER | RAW)
    # When the camera wrote both formats, score the JPEG and keep the RAW for export.
    jpegs = {(p.parent, p.stem.casefold()) for p in files if p.suffix.lower() in {".jpg", ".jpeg"}}
    files = [p for p in files if p.suffix.lower() not in RAW or (p.parent, p.stem.casefold()) not in jpegs]
    scorer = Scorer()
    photos, errors = [], []
    for index, path in enumerate(files, 1):
        if cancelled():
            return [], errors
        try:
            photos.append(scorer.analyze(path))
        except (OSError, ValueError, ImportError, RuntimeError, cv2.error) as exc:
            errors.append(f"{path.name}: {exc}")
        progress(index, len(files))
    return group_bursts(photos, *settings[profile]), errors
