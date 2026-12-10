"""Finding photos, pairing RAW with JPEG, fast previews and capture metadata.

Decoding is the slowest step on modest laptops, so previews come from the smallest source that is
good enough: the JPEG decoder's draft mode (decodes at 1/2, 1/4 or 1/8 scale) and the JPEG preview
embedded in camera RAW files. Full RAW demosaicing is never needed for culling.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageOps

RASTER = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic"}
RAW = {".cr2", ".cr3", ".nef", ".nrw", ".arw", ".raf", ".dng", ".rw2", ".orf", ".pef", ".srw", ".3fr", ".iiq"}
SKIP_DIRS = {".studioslate-cull", "Culled", "Highlights", "Album picks", "$RECYCLE.BIN", "System Volume Information"}


@dataclass
class Source:
    """One shot: the file we score (JPEG when there is one) and its RAW companion, if any."""

    path: Path
    raw: Path | None = None

    @property
    def rel(self) -> str:
        return self.path.as_posix()


@dataclass
class Meta:
    captured: float | None = None  # seconds since epoch, UTC, as the camera recorded it
    camera_model: str = ""
    camera_serial: str = ""
    lens: str = ""
    iso: int | None = None
    exposure: str = ""
    focal: float | None = None
    exposure_bias: float | None = None  # EXIF exposure compensation, stops
    width: int = 0
    height: int = 0
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def camera(self) -> str:
        """A stable key for one camera body (serial when the camera writes it)."""
        return f"{self.camera_model or 'Unknown camera'}#{self.camera_serial}" if self.camera_serial else (
            self.camera_model or "Unknown camera"
        )


def discover(folder: Path) -> list[Source]:
    """Every photo under `folder`, JPEG and RAW of the same shot paired (the JPEG is scored)."""
    files: list[Path] = []
    for path in folder.rglob("*"):
        if any(part in SKIP_DIRS or part.startswith(".studioslate-cull") for part in path.relative_to(folder).parts[:-1]):
            continue
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in RASTER | RAW:
            if not path.name.startswith("._"):  # macOS resource forks on exFAT cards
                files.append(path)
    by_stem: dict[tuple[Path, str], list[Path]] = {}
    for path in files:
        by_stem.setdefault((path.parent, path.stem.casefold()), []).append(path)
    sources = []
    for group in by_stem.values():
        raw = [path for path in group if path.suffix.lower() in RAW]
        jpeg = [path for path in group if path.suffix.lower() in {".jpg", ".jpeg"}]
        if len(raw) == len(jpeg) == 1:
            sources.append(Source(path=jpeg[0], raw=raw[0]))
            sources.extend(Source(path) for path in group if path not in (jpeg[0], raw[0]))
        else:
            sources.extend(Source(path) for path in group)
    return sorted(sources, key=lambda s: s.path.as_posix().casefold())


def _parse_time(value: str | None, sub: str | None = None, offset: str | None = None) -> float | None:
    if not value:
        return None
    try:
        moment = datetime.strptime(value.strip()[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    if sub and sub.strip().isdigit():
        moment += timedelta(seconds=float(f"0.{sub.strip()}"))
    tz = timezone.utc
    if offset and len(offset.strip()) >= 6 and offset.strip()[0] in "+-":
        sign = 1 if offset.strip()[0] == "+" else -1
        hours, minutes = offset.strip()[1:6].split(":")
        tz = timezone(sign * timedelta(hours=int(hours), minutes=int(minutes)))
    return moment.replace(tzinfo=tz).timestamp()


def exposure_bias(path: Path) -> float | None:
    """EXIF exposure compensation, in stops, when the original records it."""
    try:
        if path.suffix.lower() in RAW:
            import exifread

            with path.open("rb") as handle:
                tags = exifread.process_file(handle, details=False, stop_tag="ExposureBiasValue")
            value = tags.get("EXIF ExposureBiasValue")
            return float(value.values[0]) if value else None
        with Image.open(path) as image:
            value = image.getexif().get_ifd(0x8769).get(37380)
            return float(value) if value is not None else None
    except (OSError, ValueError, TypeError, ZeroDivisionError, AttributeError, IndexError):
        return None


def _raw_meta(path: Path) -> Meta:
    """EXIF from a RAW file (exifread reads the TIFF-based RAW containers)."""
    import exifread

    with path.open("rb") as handle:
        tags = exifread.process_file(handle, details=False, stop_tag="UNDEF")
    get = lambda key: str(tags[key]).strip() if key in tags else None  # noqa: E731
    meta = Meta(
        captured=_parse_time(
            get("EXIF DateTimeOriginal") or get("Image DateTime"),
            get("EXIF SubSecTimeOriginal"),
            get("EXIF OffsetTimeOriginal"),
        ),
        camera_model=get("Image Model") or "",
        camera_serial=get("EXIF BodySerialNumber") or get("MakerNote SerialNumber") or "",
        lens=get("EXIF LensModel") or "",
        exposure=get("EXIF ExposureTime") or "",
    )
    iso = get("EXIF ISOSpeedRatings")
    meta.iso = int(iso) if iso and iso.isdigit() else None
    bias = tags.get("EXIF ExposureBiasValue")
    try:
        meta.exposure_bias = float(bias.values[0]) if bias else None
    except (ValueError, TypeError, ZeroDivisionError, AttributeError, IndexError):
        pass
    return meta


def _exif_meta(image: Image.Image) -> Meta:
    exif = image.getexif()
    sub = exif.get_ifd(0x8769)
    meta = Meta(
        captured=_parse_time(
            sub.get(36867) or exif.get(306), sub.get(37521), sub.get(36881)  # DateTimeOriginal, SubSec, Offset
        ),
        camera_model=str(exif.get(272) or "").strip(),
        camera_serial=str(sub.get(42033) or "").strip(),  # BodySerialNumber
        lens=str(sub.get(42036) or "").strip(),
    )
    iso = sub.get(34855)
    meta.iso = int(iso[0] if isinstance(iso, tuple) else iso) if iso else None
    if sub.get(33434):
        t = float(sub.get(33434))
        meta.exposure = f"1/{round(1 / t)}" if 0 < t < 1 else f"{t:g}"
    if sub.get(37386):
        meta.focal = float(sub.get(37386))
    try:
        bias = sub.get(37380)
        meta.exposure_bias = float(bias) if bias is not None else None
    except (ValueError, TypeError, ZeroDivisionError):
        pass
    return meta


def load(source: Source, size: int = 1280) -> tuple[Image.Image, Meta]:
    """A preview at most `size` pixels on the long edge, upright, and the shot's metadata."""
    path = source.path
    if path.suffix.lower() in RAW:
        import rawpy

        try:
            with rawpy.imread(str(path)) as raw:
                thumb = raw.extract_thumb()
        except Exception as exc:  # LibRawError and friends: unreadable or unsupported file
            raise OSError(f"Can't read the RAW preview ({type(exc).__name__})") from exc
        if thumb.format == rawpy.ThumbFormat.JPEG:
            image = Image.open(io.BytesIO(thumb.data))
        else:
            image = Image.fromarray(thumb.data)
        meta = _raw_meta(path)
        exif_from_thumb = image.getexif() if hasattr(image, "getexif") else None
        if exif_from_thumb and not meta.captured:
            bias, meta = meta.exposure_bias, _exif_meta(image)
            meta.exposure_bias = bias  # the RAW's own record, as before
    else:
        image = Image.open(path)
        meta = _exif_meta(image)
        if source.raw is not None and not meta.camera_serial:
            try:
                raw_meta = _raw_meta(source.raw)
                meta.camera_serial = raw_meta.camera_serial
            except Exception:
                pass
    with image:
        meta.width, meta.height = image.size
        # JPEG: decode at 1/2, 1/4 or 1/8 scale. Ask for the long edge only, so a 6000x4000 frame
        # decodes at 1/4 (1500x1000) for a 1500 px preview instead of 1/2.
        w, h = image.size
        box = (size, max(1, size * h // w)) if w >= h else (max(1, size * w // h), size)
        image.draft("RGB", box)
        out = ImageOps.exif_transpose(image).convert("RGB")
    out.thumbnail((size, size), Image.Resampling.BILINEAR)
    if meta.captured is None:
        meta.captured = path.stat().st_mtime
        meta.extra["time_source"] = "file"
    return out, meta
