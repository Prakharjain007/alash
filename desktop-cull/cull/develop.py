"""Local photo development and skin-masked retouching."""
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from cull import portrait
from cull.media import RAW
from cull.release_check import MODELS, SKIN_MODEL

MASK = MODELS / SKIN_MODEL
LOOK_FIELDS = ("exposure", "warmth", "contrast", "highlights", "shadows", "saturation")
LOOKS = dict(zip(
    ("Neutral", "Warm Ceremony", "Soft Portrait", "Editorial", "Film Matte", "Golden Hour",
     "Crisp Stage", "Candlelight", "Vivid Festive", "Cool Evening", "Soft Monochrome", "High Contrast B&W"),
    ((0, 0, 0, 0, 0, 0), (0, 5, 3, -12, 10, 1), (0.1, 2, -9, -10, 16, -6),
     (0, -2, 13, -10, 2, -11), (0.05, 3, -20, -12, 24, -15), (0, 8, 0, -20, 9, 8),
     (0, -3, 16, -15, 8, 4), (0, 5, 7, -16, 5, -8), (0, 2, 8, -8, 10, 14),
     (0, -7, 6, -10, 9, -6), (0.05, 0, -10, -10, 15, -100), (0, 0, 22, -12, 2, -100)),
))


def load_original(path: Path) -> Image.Image:
    if path.suffix.lower() in RAW:
        import rawpy

        with rawpy.imread(str(path)) as raw:
            return Image.fromarray(raw.postprocess(use_camera_wb=True, no_auto_bright=True))
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGB")


def suggest(image: Image.Image) -> tuple[float, int]:
    sample = np.asarray(ImageOps.contain(image, (256, 256)), dtype=np.float32)
    light = cv2.cvtColor(sample, cv2.COLOR_RGB2GRAY)
    mid, bright = np.percentile(light, [60, 98])
    exposure = min(np.log2(125 / max(mid, 1)), np.log2(245 / max(bright, 1)))
    # Adjust warmth only when enough near-neutral midtones support a cast estimate.
    neutral = sample[(light > 65) & (light < 210) & (np.ptp(sample, axis=2) < 25)]
    warmth = int(np.clip(-np.median(neutral[:, 0] - neutral[:, 2]), -12, 12)) if len(neutral) >= 100 else 0
    return round(float(np.clip(exposure, -0.45, 0.45)), 2), warmth


def tone(image, look="Neutral", examples=(), camera=None, auto=True):
    exposure, warmth = suggest(image)
    baseline = (exposure, warmth, 0, 0, 0, 0) if auto else (0,) * 6
    offsets = LOOKS.get(look, LOOKS["Neutral"]) if isinstance(look, str) else look
    if examples:
        nearby = sorted(examples, key=lambda item: abs(item["exposure"] - exposure)
                        + abs(item["warmth"] - warmth) / 24
                        + (0.35 if camera and item["camera"] != camera else 0))[:7]
        offsets = np.clip(np.median([item["offsets"] for item in nearby], axis=0),
                          [-1.2, -20, -65, -65, -65, -100], [1.2, 20, 65, 65, 65, 65])
        if abs(offsets[5]) < 95:
            offsets *= min(1, 0.5 + len(nearby) / 6)
    values = np.clip(np.asarray(baseline) + offsets, [-2, -30, -100, -100, -100, -100],
                     [2, 30, 100, 100, 100, 100])
    return dict(zip(LOOK_FIELDS, [round(float(values[0]), 2), *map(lambda value: int(round(value)), values[1:])]))


def crop_box(size, ratio, faces=()):
    width, height = size
    if ratio == "original":
        return (0, 0, width, height)
    a, b = map(int, ratio.split(":"))
    crop_w = min(width, max(1, round(height * a / b)))
    crop_h = min(height, max(1, round(width * b / a)))
    cx, cy = width / 2, height / 2
    if faces:
        x0 = min(x - 0.3 * w for x, y, w, h in faces)
        x1 = max(x + 1.3 * w for x, y, w, h in faces)
        y0 = min(y - 0.4 * h for x, y, w, h in faces)
        y1 = max(y + 2.0 * h for x, y, w, h in faces)
        cx, cy = (x0 + x1) * width / 2, (y0 + y1) * height / 2
    left = min(width - crop_w, max(0, round(cx - crop_w / 2)))
    top = min(height - crop_h, max(0, round(cy - crop_h / 2)))
    return left, top, left + crop_w, top + crop_h


def spot_suggestions(image, faces):
    """Suggest only small dark detail on confident facial skin. Applying a spot is explicit."""
    if not faces or not MASK.is_file():
        return []
    sample = np.asarray(ImageOps.contain(image, (896, 896)))
    height, width = sample.shape[:2]
    with SkinRetoucher() as session:
        confidence = session.skin_confidence(sample)
    hsv = cv2.cvtColor(sample, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(sample, cv2.COLOR_RGB2GRAY).astype(np.float32)
    candidates = []
    for x, y, w, h in faces:
        left, right = max(0, round(x * width)), min(width, round((x + w) * width))
        top, bottom = max(0, round(y * height)), min(height, round((y + h) * height))
        if min(right - left, bottom - top) < 38:
            continue
        region = np.s_[top:bottom, left:right]
        gray_face, hsv_face = gray[region], hsv[region]
        detail = cv2.GaussianBlur(gray_face, (0, 0), 2) - gray_face
        mask = (detail > 13) & (confidence[region] > 0.93) & (gray_face > 30)
        mask &= ~(((hsv_face[..., 0] < 28) | (hsv_face[..., 0] > 165)) & (hsv_face[..., 1] > 120))
        rx, ry = np.meshgrid(np.linspace(0, 1, detail.shape[1]), np.linspace(0, 1, detail.shape[0]))
        mask &= (ry > 0.48) & (ry < 0.78) & (((rx > 0.15) & (rx < 0.37)) | ((rx > 0.63) & (rx < 0.85)))
        count, _, stats, centers = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
        for index in range(1, count):
            if 2 <= stats[index, cv2.CC_STAT_AREA] <= 18:
                sx, sy = centers[index]
                radius = max(2, 0.85 * max(stats[index, cv2.CC_STAT_WIDTH], stats[index, cv2.CC_STAT_HEIGHT]))
                candidates.append((float(detail[round(sy), round(sx)]),
                                   [(left + sx) / width, (top + sy) / height, min(0.01, radius / min(width, height))]))
    return [point for _, point in sorted(candidates, reverse=True)[:12]]


def relight_faces(image, effects):
    landmarks = []
    if any(effect.get("eyes") for effect in effects):
        sample = ImageOps.contain(image, (960, 960))
        detector = cv2.FaceDetectorYN.create(str(MODELS / "yunet.onnx"), "", sample.size, 0.75, 0.3, 100)
        _, detected = detector.detect(cv2.cvtColor(np.asarray(sample), cv2.COLOR_RGB2BGR))
        if detected is not None:
            scale = np.asarray(sample.size * 4)
            landmarks = detected[:, :8] / scale
    for effect in effects:
        x, y, w, h = effect["box"]
        lift, eyes = effect.get("light", 0), effect.get("eyes", 0)
        if not (lift or eyes):
            continue
        box = (max(0, int(x * image.width)), max(0, int(y * image.height)),
               min(image.width, round((x + w) * image.width)), min(image.height, round((y + h) * image.height)))
        if min(box[2] - box[0], box[3] - box[1]) < 8:
            continue
        patch = np.asarray(image.crop(box), dtype=np.float32)
        xx, yy = np.meshgrid(np.linspace(0, 1, patch.shape[1]), np.linspace(0, 1, patch.shape[0]))
        face = np.maximum(0, 1 - ((xx - 0.5) / 0.49) ** 2 - ((yy - 0.54) / 0.46) ** 2) ** 2
        eye_mask = np.zeros_like(face)
        if eyes and len(landmarks):
            nearest = min(landmarks, key=lambda row: abs(row[0] + row[2] / 2 - x - w / 2) / w
                          + abs(row[1] + row[3] / 2 - y - h / 2) / h)
            if abs(nearest[0] + nearest[2] / 2 - x - w / 2) <= 0.22 * w and abs(
                    nearest[1] + nearest[3] / 2 - y - h / 2) <= 0.22 * h:
                for eye_x, eye_y in nearest[4:8].reshape(2, 2):
                    ex, ey = (eye_x - x) / w, (eye_y - y) / h
                    eye_mask += np.maximum(0, 1 - ((xx - ex) / 0.13) ** 2 - ((yy - ey) / 0.07) ** 2) ** 2
        luminance = patch.mean(axis=2) / 255
        adjustment = (face * lift * 0.70 + eye_mask * eyes * 0.38) * luminance * (1 - luminance)
        region = np.clip(patch + adjustment[..., None], 0, 255).round().astype(np.uint8)
        image.paste(Image.fromarray(region), box[:2])
    return image


class SkinRetoucher(AbstractContextManager):
    """Keep one lazy segmentation engine for a sequence of renders on the same thread."""

    def __init__(self):
        self.engine = None
        self.landmarker = None

    def _segments(self, sample: np.ndarray):
        import mediapipe as mp

        if self.engine is None:
            options = mp.tasks.vision.ImageSegmenterOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(MASK)),
                output_category_mask=False,
                output_confidence_masks=True,
            )
            self.engine = mp.tasks.vision.ImageSegmenter.create_from_options(options)
        return self.engine.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=sample)).confidence_masks

    def confidence(self, sample: np.ndarray, background=False) -> np.ndarray:
        masks = self._segments(sample)
        if background:
            return masks[0].numpy_view().copy()
        return np.maximum(masks[2].numpy_view(), masks[3].numpy_view())

    def skin_confidence(self, sample: np.ndarray) -> np.ndarray:
        return self.confidence(sample)

    def face_skin_confidence(self, sample: np.ndarray) -> np.ndarray:
        return self._segments(sample)[3].numpy_view().copy()

    def portrait_features(self, sample: np.ndarray) -> list[np.ndarray] | None:
        import mediapipe as mp

        vision = mp.tasks.vision
        if self.landmarker is None:
            options = vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(MODELS / "face_landmarker.task")),
                min_face_detection_confidence=.55,
            )
            self.landmarker = vision.FaceLandmarker.create_from_options(options)
        result = self.landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=sample))
        if not result.face_landmarks:
            return None
        height, width = sample.shape[:2]
        points = np.array([(round(p.x * width), round(p.y * height)) for p in result.face_landmarks[0]], np.int32)
        groups = vision.FaceLandmarksConnections
        if abs(points[1, 0] / width - .5) > .25:
            return None
        return [points[sorted({index for link in group for index in (link.start, link.end)})]
                for group in (groups.FACE_LANDMARKS_FACE_OVAL, groups.FACE_LANDMARKS_LEFT_EYE,
                              groups.FACE_LANDMARKS_RIGHT_EYE, groups.FACE_LANDMARKS_LEFT_EYEBROW,
                              groups.FACE_LANDMARKS_RIGHT_EYEBROW, groups.FACE_LANDMARKS_LIPS)]

    def __exit__(self, exc_type, exc_value, traceback):
        if self.engine is not None:
            engine, self.engine = self.engine, None
            engine.close()
        if self.landmarker is not None:
            landmarker, self.landmarker = self.landmarker, None
            landmarker.close()


def portrait_retouch(image, settings, faces, retoucher=None, *, overlay=False):
    settings = {**portrait.PRESETS["Natural"], "brightness": 0, "contrast": 0, "warmth": 0, **settings}
    if settings.get("face_box"):
        faces = [settings["face_box"]]
    with (nullcontext(retoucher) if retoucher is not None else SkinRetoucher()) as session:
        return portrait.apply(image, settings, faces, session, overlay=overlay)


def retouch(image: Image.Image, strength: int, *, retoucher: SkinRetoucher | None = None) -> Image.Image:
    if not strength:
        return image
    sample = ImageOps.contain(image, (768, 768)) if max(image.size) > 768 else image
    with (nullcontext(retoucher) if retoucher is not None else SkinRetoucher()) as session:
        skin = session.skin_confidence(np.asarray(sample))
    mask = np.clip((skin - 0.80) * 5, 0, 1)
    # Feather inwards to keep uncertain boundaries and non-skin detail untouched.
    feathered = cv2.GaussianBlur(cv2.erode(mask, np.ones((7, 7), np.uint8)), (7, 7), 0)
    alpha = Image.fromarray((np.minimum(mask, feathered) * (strength / 100) * 165).astype(np.uint8))
    if alpha.size != image.size:
        alpha = alpha.resize(image.size, Image.Resampling.BILINEAR)
    bounds = alpha.getbbox()
    if bounds is None:
        return image
    x0, y0, x1, y1 = bounds
    # Keep neighbouring samples for the bilateral filter at the edges of the crop.
    box = (max(0, x0 - 3), max(0, y0 - 3), min(image.width, x1 + 3), min(image.height, y1 + 3))
    original = image.crop(box)
    smooth = Image.fromarray(cv2.bilateralFilter(np.asarray(original), 7, 19, 12))
    output = image.copy()
    output.paste(Image.composite(smooth, original, alpha.crop(box)), box)
    return output


def develop(image: Image.Image, exposure: float, warmth: int, skin: int, *,
            retoucher: SkinRetoucher | None = None, contrast=0, highlights=0, shadows=0,
            saturation=0, crop="original", spots=(), background=0, face_crop=False, faces=(),
            face_effects=(), background_colour=None, cutout=False, replacement_image=None,
            portrait_settings=None) -> Image.Image:
    if spots:
        image = image.copy()
        for spot in spots:
            x, y = spot[:2]
            radius = max(2, round(min(image.size) * (spot[2] if len(spot) == 3 else 0.012)))
            cx, cy = round(x * (image.width - 1)), round(y * (image.height - 1))
            left, top = max(0, cx - 2 * radius), max(0, cy - 2 * radius)
            patch = np.asarray(image.crop((left, top, min(image.width, cx + 2 * radius + 1),
                                           min(image.height, cy + 2 * radius + 1))))
            mask = np.zeros(patch.shape[:2], dtype=np.uint8)
            cv2.circle(mask, (cx - left, cy - top), radius, 255, -1)
            image.paste(Image.fromarray(cv2.inpaint(patch, mask, 3, cv2.INPAINT_TELEA)), (left, top))
    if portrait_settings is not None:
        image = portrait_retouch(image, portrait_settings, faces, retoucher)
    elif skin:
        image = retouch(image, skin, retoucher=retoucher)
    if face_effects:
        image = relight_faces(image.copy(), face_effects)
    alpha = None
    replacing = background_colour or cutout or replacement_image is not None
    if background or replacing:
        sample = ImageOps.contain(image, (768, 768))
        with (nullcontext(retoucher) if retoucher is not None else SkinRetoucher()) as session:
            confidence = session.confidence(np.asarray(sample), background=True)
        if np.mean(confidence < 0.2) >= 0.005:
            threshold = 0.35 if replacing else 0.8
            mask = Image.fromarray((np.clip((confidence - threshold) / (1 - threshold), 0, 1) * 255).astype(np.uint8))
            mask = mask.resize(image.size, Image.Resampling.BILINEAR)
            if replacing:
                alpha = ImageOps.invert(mask)
            else:
                blurred = image.filter(ImageFilter.GaussianBlur(max(1, min(image.size) * background / 4000)))
                image = Image.composite(blurred, image, mask)
        elif replacing:
            raise ValueError("No confident foreground was found for background replacement.")
    if exposure or warmth or contrast or highlights or shadows:
        gain = 2 ** exposure
        levels = np.arange(256) / 255
        curve = (levels - 0.5) * (1 + contrast / 100) + 0.5
        curve += (shadows * (1 - levels) ** 2 + highlights * levels ** 2) * levels * (1 - levels) / 60
        channels = [
            channel.point(np.clip(np.rint(curve * 255 * gain * balance), 0, 255).astype(int).tolist())
            for channel, balance in zip(image.split(), (1 + warmth / 100, 1, 1 - warmth / 100))
        ]
        image = Image.merge("RGB", channels)
    if saturation:
        image = ImageEnhance.Color(image).enhance(1 + saturation / 100)
    if alpha is not None:
        if cutout:
            image.putalpha(alpha)
        elif replacement_image is not None:
            backdrop = ImageOps.fit(replacement_image, image.size, method=Image.Resampling.LANCZOS)
            image = Image.composite(image, backdrop, alpha)
        else:
            image = Image.composite(image, Image.new("RGB", image.size, background_colour), alpha)
    if crop != "original":
        image = image.crop(crop_box(image.size, crop, faces if face_crop else ()))
    return image


def save_render(image, output, format="JPEG", quality=95, profile=None):
    options = {"icc_profile": profile} if profile else {}
    if format == "JPEG":
        if image.mode == "RGBA":
            image = Image.composite(image.convert("RGB"), Image.new("RGB", image.size, "white"), image.getchannel("A"))
        options.update(quality=quality, subsampling=0)
    elif format == "WEBP":
        options.update(quality=quality, method=4, exact=True)
    elif format == "TIFF":
        options.update(compression="tiff_deflate")
    image.save(output, format=format, **options)
