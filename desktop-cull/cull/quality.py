"""Subject, framing and shot-type measurements from plain image statistics (no model weights).

Measured once per photo (in the analysis workers, or later from the cached 1500 px preview for
catalogs analysed before these checks existed) and saved in the photo's `features` JSON:

- Subject sharpness: Laplacian energy on the faces (YuNet boxes) or, without faces, on the most
  salient region (spectral-residual saliency). A sharp subject on a soft background is shallow depth
  of field, not blur.
- Motion versus focus blur: gradient coherence measured on the subject region.
- Missing subject: histogram entropy, blank tiles, saliency concentration and edge density.
- Framing: faces cut by the frame edge, and the tilt of strong horizontal or vertical lines.

Scoring turns these into flags relative to the shoot (`cull/scoring.py`); nothing here decides.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

QUALITY_VERSION = 1  # stored as features["quality_v"]; older catalogs are backfilled from previews


# --- saliency and subject -------------------------------------------------------------------------


def saliency(gray: np.ndarray, size: int = 64) -> np.ndarray:
    """Spectral-residual saliency (Hou and Zhang, 2007) on a small copy, scaled to 0..1."""
    small = cv2.resize(gray, (size, size), interpolation=cv2.INTER_AREA).astype(np.float32)
    spectrum = np.fft.fft2(small)
    log_amplitude = np.log(np.abs(spectrum) + 1e-6)
    residual = log_amplitude - cv2.blur(log_amplitude, (3, 3))
    salient = np.abs(np.fft.ifft2(np.exp(residual + 1j * np.angle(spectrum)))) ** 2
    salient = cv2.GaussianBlur(salient.astype(np.float32), (0, 0), size / 24)
    # The transform rings at the borders; damp a thin frame so it never wins.
    salient[:2, :] *= 0.3
    salient[-2:, :] *= 0.3
    salient[:, :2] *= 0.3
    salient[:, -2:] *= 0.3
    return salient / (float(salient.max()) + 1e-9)


def _resize(gray: np.ndarray, width: int) -> np.ndarray:
    if gray.shape[1] <= width:
        return gray
    return cv2.resize(gray, (width, max(1, round(width * gray.shape[0] / gray.shape[1]))), interpolation=cv2.INTER_AREA)


def _laplacian_energy(gray: np.ndarray) -> float:
    if gray.size < 64:
        return 0.0
    return float(cv2.Laplacian(gray, cv2.CV_32F, ksize=3).var())


def coherence(gray: np.ndarray) -> float:
    """Structure-tensor coherence: near 1 when edges share one direction (motion), lower otherwise."""
    if gray.size < 64:
        return 0.0
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    jxx, jyy, jxy = float((gx * gx).mean()), float((gy * gy).mean()), float((gx * gy).mean())
    total = jxx + jyy
    return 0.0 if total < 1e-6 else math.sqrt((jxx - jyy) ** 2 + 4 * jxy * jxy) / total


def blur_metric(gray: np.ndarray) -> tuple[float, float]:
    """No-reference perceived blur (Crete-Roffet et al., 2007) along rows and columns, 0 sharp .. 1 soft.

    Re-blurs the image and measures how much of its local contrast survives. Flat areas barely
    count, so a plain sky or wall doesn't read as soft the way a low Laplacian energy does. Blur
    along one direction only (camera or subject movement) shows as a gap between the two values."""
    if gray.shape[0] < 12 or gray.shape[1] < 12:
        return 0.0, 0.0
    image = gray.astype(np.float32)
    values = []
    for axis, kernel in ((1, (9, 1)), (0, (1, 9))):  # along rows, then along columns
        reblurred = cv2.blur(image, kernel)
        original = np.abs(np.diff(image, axis=axis))
        softened = np.abs(np.diff(reblurred, axis=axis))
        total = float(original.sum())
        kept = float(np.maximum(0.0, original - softened).sum())
        values.append((total - kept) / total if total > 1e-6 else 0.0)
    return values[0], values[1]


def _face_crop(gray: np.ndarray, box: list[int], scale: float, inner: float = 0.6) -> np.ndarray:
    """The central part of a face box (skin, eyes, mouth; no hair or background), at most 128 px."""
    x, y, w, h = (v * scale for v in box)
    cx, cy = x + w / 2, y + h / 2
    half_w, half_h = w * inner / 2, h * inner / 2
    x0, x1 = int(max(0, cx - half_w)), int(min(gray.shape[1], cx + half_w))
    y0, y1 = int(max(0, cy - half_h)), int(min(gray.shape[0], cy + half_h))
    crop = gray[y0:y1, x0:x1]
    if crop.size == 0:
        return crop
    side = max(crop.shape)
    if side > 128:  # a common scale, so big and small faces measure alike; never upscale
        factor = 128 / side
        crop = cv2.resize(crop, (max(1, round(crop.shape[1] * factor)), max(1, round(crop.shape[0] * factor))),
                          interpolation=cv2.INTER_AREA)
    return crop


def main_faces(boxes: list[list[int]]) -> list[list[int]]:
    """Faces at least half the size of the largest one and big enough to judge (24 px)."""
    sizes = [max(box[2], box[3]) for box in boxes]
    largest = max(sizes, default=0)
    return [box for box, size in zip(boxes, sizes) if size >= max(24, 0.5 * largest)]


def subject(gray: np.ndarray, small: np.ndarray, face_boxes: list[list[int]], frame_size: tuple[int, int]) -> dict:
    """Sharpness and motion of the subject (faces, else the salient region) and of the rest.

    `small` is a 512 px copy for the whole-frame measures; faces are cut from `gray` (1024 px)."""
    salient = saliency(small)
    flat = np.sort(salient.ravel())[::-1]
    top = max(1, flat.size // 10)
    concentration = float(flat[:top].sum() / (flat.sum() + 1e-9))  # ~0.1 diffuse, >0.4 one clear subject
    mask_small = salient >= 0.4
    if mask_small.mean() < 0.02:
        mask_small = salient >= np.percentile(salient, 95)
    mask = cv2.resize(mask_small.astype(np.uint8), (small.shape[1], small.shape[0]),
                      interpolation=cv2.INTER_NEAREST).astype(bool)
    lap = cv2.Laplacian(small, cv2.CV_32F, ksize=3)
    inside, outside = lap[mask], lap[~mask]
    out = {
        "saliency_concentration": concentration,
        "salient_area": float(mask_small.mean()),
        "salient_sharpness": float(inside.var()) if inside.size > 64 else 0.0,
        "background_sharpness": float(outside.var()) if outside.size > 64 else 0.0,
    }
    ys, xs = np.nonzero(mask_small)
    if len(xs):
        size = mask_small.shape[0]
        x0, x1 = xs.min() * small.shape[1] // size, (xs.max() + 1) * small.shape[1] // size
        y0, y1 = ys.min() * small.shape[0] // size, (ys.max() + 1) * small.shape[0] // size
        region = small[y0:y1, x0:x1]
        out["salient_motion"] = coherence(region)
        out["salient_blur"] = float(np.mean(blur_metric(region)))
        out["salient_centre"] = [float((xs.mean() + 0.5) / size), float((ys.mean() + 0.5) / size)]
    faces = main_faces(face_boxes)
    if faces:
        scale = gray.shape[1] / frame_size[0]
        values = []
        for box in faces:
            crop = _face_crop(gray, box, scale)
            if crop.size >= 144:
                values.append((_laplacian_energy(crop), coherence(crop), float(np.mean(blur_metric(crop)))))
        if values:
            sharpest = max(values)
            out["face_sharpness"], out["face_motion"], out["face_blur"] = sharpest
    return out


# --- missing subject --------------------------------------------------------------------------------


def emptiness(gray: np.ndarray) -> dict:
    """Signals for blank or accidental frames: floor, ceiling, wall, lens cap, a swing of the camera."""
    hist = cv2.calcHist([gray], [0], None, [64], [0, 256]).ravel()
    p = hist / (hist.sum() + 1e-9)
    entropy = float(-(p[p > 0] * np.log2(p[p > 0])).sum())  # bits, 0..6
    small = cv2.resize(gray, (256, max(1, round(256 * gray.shape[0] / gray.shape[1]))), interpolation=cv2.INTER_AREA)
    h, w = small.shape
    tiles = [small[i * h // 8:(i + 1) * h // 8, j * w // 8:(j + 1) * w // 8] for i in range(8) for j in range(8)]
    blank = sum(1 for tile in tiles if tile.size and float(tile.std()) < 4.0) / len(tiles)
    edges = cv2.Canny(small, 60, 160)
    return {"entropy": entropy, "blank_tiles": blank, "edge_density": float((edges > 0).mean())}


# --- framing ------------------------------------------------------------------------------------------


TEXTURE_EDGES = 0.25  # share of edge pixels above which a frame is texture; real scenes sit near 0.02-0.15


def horizon_tilt(gray: np.ndarray) -> tuple[float, float]:
    """(degrees, support): how far strong near-horizontal lines (and central near-vertical lines) lean.

    Support is the length of the agreeing lines divided by the frame diagonal; below about 1 the
    angle means little. Verticals near the frame edges are ignored (wide-angle lenses lean them)."""
    small = _resize(gray, 512)
    h, w = small.shape
    smooth = cv2.GaussianBlur(small, (3, 3), 0)
    edges = cv2.Canny(smooth, 50, 150)
    if np.count_nonzero(edges) > TEXTURE_EDGES * edges.size:
        return 0.0, 0.0  # all texture (foliage, sequins, noise): no line can be told apart
    # Keep only edge pixels that can lie on a near-horizontal line, or a near-vertical one in the centre.
    # Textured frames (foliage, fabric, crowds) otherwise feed Hough thousands of useless pixels.
    gx = np.abs(cv2.Sobel(smooth, cv2.CV_32F, 1, 0, ksize=3))
    gy = np.abs(cv2.Sobel(smooth, cv2.CV_32F, 0, 1, ksize=3))
    slope = math.tan(math.radians(15))  # the check flags leans up to 12 degrees
    keep = gx <= slope * gy
    centre = np.zeros_like(keep)
    centre[:, int(0.2 * w):int(0.8 * w) + 1] = True
    keep |= centre & (gy <= slope * gx)
    edges[~keep] = 0
    lines = cv2.HoughLinesP(edges, 1, np.pi / 360, threshold=60, minLineLength=int(0.15 * w), maxLineGap=6)
    if lines is None:
        return 0.0, 0.0
    deviations, lengths = [], []
    for x0, y0, x1, y1 in lines[:, 0, :]:
        dx, dy = float(x1 - x0), float(y1 - y0)
        length = math.hypot(dx, dy)
        angle = math.degrees(math.atan2(dy, dx))
        angle = (angle + 90) % 180 - 90  # -90..90
        if abs(angle) <= 20:
            deviation = angle
        elif abs(angle) >= 70 and 0.2 * w <= (x0 + x1) / 2 <= 0.8 * w:
            deviation = angle - math.copysign(90, angle)
        else:
            continue
        deviations.append(deviation)
        lengths.append(length)
    if not deviations:
        return 0.0, 0.0
    order = np.argsort(deviations)
    values, weights = np.asarray(deviations)[order], np.asarray(lengths)[order]
    median = float(values[np.searchsorted(np.cumsum(weights), weights.sum() / 2)])
    agreeing = float(weights[np.abs(values - median) <= 1.5].sum())
    return median, agreeing / math.hypot(w, h)


def face_edge_cut(face_boxes: list[list[int]], frame_size: tuple[int, int]) -> float:
    """Largest share of a main face that falls outside the frame (0 when every face is whole).

    The top edge gets more room: tight portraits often crop the top of the head on purpose."""
    width, height = frame_size
    worst = 0.0
    for x, y, w, h in main_faces(face_boxes):
        if w <= 0 or h <= 0:
            continue
        # Box sides past an edge, as a share of the box. The top allowance is 15% of the box.
        left = max(0.0, -x) / w
        right = max(0.0, x + w - width) / w
        top = max(0.0, -y - 0.15 * h) / h
        bottom = max(0.0, y + h - height) / h
        worst = max(worst, min(1.0, left + right) + min(1.0, top + bottom))
    return min(1.0, worst)


# --- everything at once -------------------------------------------------------------------------------


def measure(gray: np.ndarray, face_boxes: list[list[int]], frame_size: tuple[int, int]) -> dict:
    """All measurements for one photo. `gray` is the 1024 px working copy; boxes are in frame_size."""
    small = _resize(gray, 512)
    tilt, support = horizon_tilt(small)
    out = {"quality_v": QUALITY_VERSION, "frame_size": [int(frame_size[0]), int(frame_size[1])],
           "tilt": tilt, "tilt_support": support, "face_cut": face_edge_cut(face_boxes, frame_size)}
    out.update(emptiness(small))
    along_rows, along_columns = blur_metric(small)
    out["frame_blur"] = (along_rows + along_columns) / 2
    out["blur_direction"] = abs(along_rows - along_columns)
    out.update(subject(gray, small, face_boxes, frame_size))
    faces = main_faces(face_boxes)
    if faces:
        out["face_height"] = max(box[3] for box in faces) / max(1, frame_size[1])
    return out


# --- interpretation (used by scoring) ---------------------------------------------------------------

SHOT_TYPES = ("portrait", "group", "candid", "detail", "wide")
SHOT_LABEL = {"portrait": "Portrait", "group": "Group", "candid": "Candid", "detail": "Detail", "wide": "Wide"}


def shot_type(features: dict, main_face_count: int) -> str | None:
    """Portrait, group, candid, detail or wide, from faces and the shape of the subject."""
    if "quality_v" not in features and not main_face_count:
        return None
    face_height = features.get("face_height", 0.0)
    if main_face_count >= 3:
        return "group"
    if main_face_count and face_height >= 0.12:
        return "portrait"
    if main_face_count and face_height >= 0.04:
        return "candid"
    concentration = features.get("saliency_concentration", 0.0)
    area = features.get("salient_area", 1.0)
    isolated = features.get("salient_sharpness", 0.0) >= 4 * max(features.get("background_sharpness", 0.0), 1.0)
    if concentration >= 0.4 and area <= 0.35 and (isolated or area <= 0.12):
        return "detail"
    return "wide"


def tilt_problem(features: dict, min_degrees: float = 2.5) -> float | None:
    """A clearly tilted horizon worth fixing (2.5 to 12 degrees with long agreeing lines).

    Larger angles are usually a deliberate Dutch angle and are left alone."""
    tilt, support = features.get("tilt"), features.get("tilt_support", 0.0)
    if tilt is None or support < 0.35:
        return None
    return tilt if min_degrees <= abs(tilt) <= 12 else None


def emptiness_problem(features: dict, faces: int) -> str | None:
    """Why the frame has no subject, or None. Faces always count as a subject."""
    if faces or "quality_v" not in features:
        return None
    luminance = features.get("luminance_median", features.get("brightness", 118))
    entropy = features.get("entropy", 6.0)
    blank = features.get("blank_tiles", 0.0)
    edges = features.get("edge_density", 1.0)
    lines = features.get("tilt_support", 0.0)
    if (luminance <= 10 or luminance >= 248) and entropy < 3.0:
        return "blank frame"
    if blank >= 0.9 and edges < 0.004:
        return "blank frame"
    if blank >= 0.6 and edges < 0.008 and lines < 0.2 and features.get("saliency_concentration", 0.0) < 0.3:
        return "no clear subject"
    return None


# --- catalogs analysed before these checks ---------------------------------------------------------


class ActionChanges:
    """Check close ritual frames for a meaningful change inside the composition."""

    def __init__(self, cat):
        from functools import lru_cache

        @lru_cache(maxsize=256)
        def thumbnail(pid):
            path = cat.cache_path(pid, "preview")
            try:
                image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
            except OSError:
                return None
            if image is None:
                return None
            small = cv2.resize(image, (128, 96), interpolation=cv2.INTER_AREA)
            return cv2.GaussianBlur(small, (3, 3), 0).astype(np.float32)

        self.thumbnail = thumbnail

    def changed(self, first, second):
        a, b = (self.thumbnail(pid) for pid in sorted((first, second)))
        if a is None or b is None:
            return False
        (x, y), agreement = cv2.phaseCorrelate(a, b)
        if agreement > 0.25 and max(abs(x), abs(y)) < 6:
            b = cv2.warpAffine(b, np.float32([[1, 0, -x], [0, 1, -y]]), (128, 96),
                               borderMode=cv2.BORDER_REPLICATE)
        difference = a - b
        difference -= np.median(difference)  # flash or exposure change across the whole frame
        central = np.abs(difference).reshape(8, 12, 8, 16).mean(axis=(1, 3))[1:7, 1:7]
        # shortcut: a visible-change check, not gesture recognition. Calibrate on held-out sequences.
        return bool(central.max() >= 30 and np.percentile(central, 90) >= 18)


def backfill(cat, threads: int = 4) -> int:
    """Measure photos analysed before these checks from their cached 1500 px previews.

    Faces, embeddings and decisions are untouched, so People names and picks survive. Returns the
    number of photos measured. Photos whose preview is missing keep their old measurements."""
    import json
    from collections import defaultdict
    from concurrent.futures import ThreadPoolExecutor

    from PIL import Image

    rows = [row for row in cat.q("""SELECT id, features FROM photos
                                    WHERE analysed > 0 AND error IS NULL AND features IS NOT NULL""")
            if json.loads(row["features"]).get("quality_v", 0) < QUALITY_VERSION]
    if not rows:
        return 0
    boxes: dict[int, list] = defaultdict(list)
    for face in cat.q("SELECT photo_id, box FROM faces WHERE box IS NOT NULL"):
        boxes[face["photo_id"]].append(json.loads(face["box"]))

    def one(row) -> tuple[str, int] | None:
        try:
            with Image.open(cat.cache_path(row["id"], "preview")) as preview:
                frame_size = preview.size
                work = preview.convert("L")
            work.thumbnail((1024, 1024))
            gray = np.asarray(work)
        except OSError:
            return None
        features = json.loads(row["features"])
        features.update(measure(gray, boxes[row["id"]], frame_size))
        return json.dumps(features), row["id"]

    with ThreadPoolExecutor(max(1, threads)) as pool:  # OpenCV and PIL release the GIL
        updates = [result for result in pool.map(one, rows) if result]
    if updates:
        cat.many("UPDATE photos SET features=? WHERE id=?", updates)
    return len(updates)
