"""Render original invitation artwork and editable overlays into portrait MP4s."""

import asyncio
import hashlib
import re
import shutil
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.background import BackgroundTask
from starlette.responses import FileResponse, Response

from app.core.permissions import Capability
from app.features.studios.dependencies import CurrentStudio
from app.integrations.storage import get_storage

router = APIRouter(prefix="/invitation-video", tags=["invitation video"])
_slots = asyncio.Semaphore(2)
_LIMIT = 20 * 1024 * 1024


async def _save(file: UploadFile, path: Path, limit: int) -> None:
    size = 0
    with path.open("wb") as output:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, "The uploaded file is too large.")
            output.write(chunk)
    if not size:
        raise HTTPException(422, "The uploaded file is empty.")


def _image(path: Path, target: Path, *, overlay: bool = False) -> None:
    try:
        with Image.open(path) as opened:
            if opened.format not in {"JPEG", "PNG", "WEBP"} or opened.width * opened.height > 20_000_000:
                raise ValueError
            if overlay and opened.size != (720, 1280):
                raise ValueError
            image = ImageOps.exif_transpose(opened).convert("RGBA" if overlay else "RGB")
            image.thumbnail((1440, 2560))
            image.save(target, "PNG")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise HTTPException(422, "Use a readable PNG, JPEG or WebP image.") from exc


async def _encode(executable: str, args: list[str]) -> None:
    process = await asyncio.create_subprocess_exec(
        executable,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-filter_complex_threads",
        "1",
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        code = await asyncio.wait_for(process.wait(), timeout=55)
    except TimeoutError, asyncio.CancelledError:
        if process.returncode is None:
            process.kill()
            await process.wait()
        raise
    if code:
        raise HTTPException(422, "The artwork or audio could not be rendered. Try a different file.")


def _format(header: bytes, *, audio: bool) -> str:
    if header[4:8] == b"ftyp":
        return "mov"
    if audio and header.startswith(b"RIFF") and header[8:12] == b"WAVE":
        return "wav"
    if audio and (
        header.startswith(b"ID3") or (len(header) > 1 and header[0] == 255 and header[1] & 224 == 224)
    ):
        return "mp3"
    raise HTTPException(422, "Use MP4 for artwork video or MP3, WAV or M4A for music.")


@router.post("/render", response_class=FileResponse, responses={200: {"content": {"video/mp4": {}}}})
async def render_invitation(
    studio: CurrentStudio,
    artwork: Annotated[UploadFile, File()],
    overlay: Annotated[UploadFile, File()],
    artwork_kind: Annotated[str, Form(pattern="^(image|video)$")],
    motion: Annotated[str, Form(pattern="^(still|fade|zoom|rise)$")],
    duration: Annotated[int, Form(ge=5, le=20)],
    music: Annotated[UploadFile | None, File()] = None,
) -> FileResponse:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise HTTPException(503, "Video export requires FFmpeg on the server.")
    if _slots.locked():
        raise HTTPException(429, "Both video render slots are busy. Try again in a moment.")

    temp = Path(tempfile.mkdtemp(prefix="slate-invitation-"))
    try:
        source, titles, output = (temp / name for name in ("source", "titles", "invitation.mp4"))
        await _save(artwork, source, _LIMIT)
        await _save(overlay, titles, 3 * 1024 * 1024)
        title_png = temp / "titles.png"
        async with _slots:
            await asyncio.to_thread(_image, titles, title_png, overlay=True)
            if artwork_kind == "image":
                backdrop = temp / "backdrop.png"
                await asyncio.to_thread(_image, source, backdrop)
                args = ["-loop", "1", "-framerate", "24", "-i", str(backdrop)]
            else:
                with source.open("rb") as input_file:
                    kind = _format(input_file.read(16), audio=False)
                args = [
                    "-stream_loop",
                    "-1",
                    "-threads",
                    "2",
                    "-protocol_whitelist",
                    "file",
                    "-enable_drefs",
                    "0",
                    "-f",
                    kind,
                    "-i",
                    str(source),
                ]
            args += ["-loop", "1", "-framerate", "24", "-i", str(title_png)]
            if music:
                song = temp / "song"
                await _save(music, song, _LIMIT)
                with song.open("rb") as input_file:
                    kind = _format(input_file.read(16), audio=True)
                args += ["-stream_loop", "-1", "-protocol_whitelist", "file"]
                if kind == "mov":
                    args += ["-enable_drefs", "0"]
                args += ["-f", kind, "-i", str(song)]

            # Fit the full artwork inside the frame so text baked into the design stays visible.
            base = (
                "[0:v]fps=24,scale=720:1280:force_original_aspect_ratio=decrease:"
                "force_divisible_by=2,pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1"
            )
            if motion == "zoom":
                base += ",zoompan=z='min(1+on*0.0001,1.035)':d=1:s=720x1280:fps=24"
            if motion == "fade":
                base += ",fade=in:0:18"
            position = "y='max(0,60-100*t)'" if motion == "rise" else "y=0"
            audio = (
                ["-map", "2:a:0", "-af", f"afade=t=out:st={duration - 1}:d=1", "-c:a", "aac"]
                if music
                else ["-map", "0:a:0?", "-c:a", "aac"]
            )
            args += [
                "-filter_complex",
                f"{base}[bg];[bg][1:v]overlay={position}[out]",
                "-map",
                "[out]",
                *audio,
                "-t",
                str(duration),
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(output),
            ]
            await _encode(ffmpeg, args)
    except TimeoutError as exc:
        shutil.rmtree(temp, ignore_errors=True)
        raise HTTPException(504, "Video export took too long. Try a shorter video.") from exc
    except BaseException:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    return FileResponse(
        output,
        media_type="video/mp4",
        filename="slate-video-invitation.mp4",
        headers={"Cache-Control": "private, no-store"},
        background=BackgroundTask(shutil.rmtree, temp, ignore_errors=True),
    )


def _template_key(studio: CurrentStudio, name: str) -> str:
    digest = hashlib.sha256(name.strip().encode()).hexdigest()
    return f"studios/{studio.studio_id}/invitation-templates/{digest}.form"


@router.put("/template", status_code=204)
async def save_template(
    request: Request, studio: CurrentStudio, name: Annotated[str, Query(min_length=1, max_length=80)]
) -> Response:
    studio.require(Capability.MEDIA_UPLOAD)
    data = await request.body()
    boundary = data.split(b"\r\n", 1)[0]
    if not re.fullmatch(rb"--[A-Za-z0-9_-]{1,70}", boundary) or not data.rstrip().endswith(boundary + b"--"):
        raise HTTPException(422, "Invalid template package.")
    await get_storage().put(_template_key(studio, name), data, "application/octet-stream")
    return Response(status_code=204)


@router.get("/template")
async def load_template(
    studio: CurrentStudio, name: Annotated[str, Query(min_length=1, max_length=80)]
) -> Response:
    studio.require(Capability.MEDIA_UPLOAD)
    store = get_storage()
    key = _template_key(studio, name)
    if await store.head(key) is None:
        raise HTTPException(404, "Template not found.")
    data = await store.get(key)
    boundary = data.split(b"\r\n", 1)[0][2:].decode("ascii")
    return Response(
        data,
        media_type=f"multipart/form-data; boundary={boundary}",
        headers={"Cache-Control": "private, no-store"},
    )
