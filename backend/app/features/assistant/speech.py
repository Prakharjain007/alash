"""Transcribe bounded microphone recordings with local speech models."""

import io
import re
import wave
from functools import lru_cache
from pathlib import Path

import anyio
import httpx
import numpy as np
import structlog
from fastapi import UploadFile
from shruti_onnx import Shruti  # type: ignore[import-untyped]
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import PayloadTooLargeError, ServiceUnavailableError, UnprocessableError
from app.features.assistant.schemas import SpeechLanguage, Transcript
from app.features.studios.dependencies import StudioContext

SAMPLE_RATE = 16_000
MAX_FRAMES = 30 * SAMPLE_RATE
MAX_BYTES = 44 + MAX_FRAMES * 2
_shruti_limit = anyio.CapacityLimiter(1)
ENGLISH_OUTPUT = re.compile(r"[A-Za-z0-9]")

log = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def _shruti(model_dir: Path) -> Shruti:
    return Shruti(model_dir, threads=2)


def _transcribe_hindi(model_dir: Path, wav: bytes) -> str:
    samples = np.frombuffer(wav, dtype="<i2", offset=44).astype(np.float32) / 32768
    text = _shruti(model_dir).transcribe(samples, language="hi", loops="cut")["text"]
    if not isinstance(text, str):
        raise ValueError("Invalid Shruti transcript")
    return text.strip()


def pcm_wave(recording: bytes) -> bytes:
    try:
        with wave.open(io.BytesIO(recording), "rb") as source:
            if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, SAMPLE_RATE):
                raise ValueError
            frames = source.getnframes()
            if not 0 < frames <= MAX_FRAMES:
                raise ValueError
            pcm = source.readframes(frames)
            if len(pcm) != frames * 2:
                raise ValueError
    except wave.Error, EOFError, ValueError:
        raise UnprocessableError("Record up to 30 seconds of audio and try again.") from None
    output = io.BytesIO()
    with wave.open(output, "wb") as target:
        target.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        target.writeframes(pcm)
    return output.getvalue()


async def transcribe(
    audio: UploadFile, language: SpeechLanguage, ctx: StudioContext, db: AsyncSession
) -> Transcript:
    settings = get_settings()
    if settings.assistant_backend == "off":
        raise ServiceUnavailableError("Enable the studio assistant to use voice input.")
    await rate_limit.hit(f"assistant:voice:{ctx.user.id}", limit=10, window_seconds=60)
    await rate_limit.hit(f"assistant:voice:studio:{ctx.studio_id}", limit=30, window_seconds=60)
    recording = await audio.read(MAX_BYTES + 1)
    if len(recording) > MAX_BYTES:
        raise PayloadTooLargeError("Record up to 30 seconds of audio.")
    wav = pcm_wave(recording)
    await db.commit()
    if language == "hi" and settings.shruti_hindi_model_dir is not None:
        try:
            text = await anyio.to_thread.run_sync(
                _transcribe_hindi, settings.shruti_hindi_model_dir, wav, limiter=_shruti_limit
            )
        except Exception as failure:
            log.warning("shruti_transcription_failed", error_type=type(failure).__name__)
        else:
            if not text:
                raise UnprocessableError("No speech was detected. Try recording again.")
            return Transcript(text=text)
    translate = language == "hi-to-en"
    whisper_url = settings.whisper_translation_base_url if translate else settings.whisper_base_url
    if whisper_url is None:
        raise ServiceUnavailableError("Hindi-to-English voice translation is unavailable.")
    # Whisper uses one encoder position per 20 ms. Budget extra context for short clips.
    minimum_context = 288 if translate else 512
    audio_context = min(1500, max(minimum_context, (len(wav) - 44 + 639) // 640 + 128))
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90, connect=3), trust_env=False) as client:
            result = await client.post(
                f"{str(whisper_url).rstrip('/')}/inference",
                files={"file": ("recording.wav", wav, "audio/wav")},
                data={
                    "language": "hi" if translate else language,
                    "translate": "true" if translate else "false",
                    "response_format": "json",
                    "audio_ctx": str(audio_context),
                    "no_timestamps": "true",
                    "temperature": "0",
                    **({"beam_size": "5"} if translate else {}),
                },
            )
            result.raise_for_status()
            text = result.json()["text"]
            if not isinstance(text, str):
                raise ValueError
    except httpx.HTTPError, KeyError, TypeError, ValueError:
        raise ServiceUnavailableError(
            "Voice transcription is unavailable. Try again or type your question."
        ) from None
    text = text.strip()
    if not text:
        raise UnprocessableError("No speech was detected. Try recording again.")
    if translate and not ENGLISH_OUTPUT.search(text):
        raise UnprocessableError("No English translation was produced. Try recording again.")
    return Transcript(text=text)
