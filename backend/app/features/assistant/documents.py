"""Validate uploads and run one capped extraction per API process."""

import asyncio
import json
import sys
from pathlib import PurePath

from fastapi import UploadFile

from app.core.errors import ServiceUnavailableError, UnprocessableError
from app.features.assistant.schemas import ChatDocument, DocumentPreview

MAX_BYTES = 3 * 1024 * 1024
_gate = asyncio.Lock()


async def preview(upload: UploadFile) -> DocumentPreview:
    raw_name = (upload.filename or "").replace(chr(92), "/").rsplit("/", 1)[-1]
    name = "".join(character for character in raw_name if character.isprintable())[-160:]
    suffix = PurePath(name).suffix.casefold()
    if suffix not in {".pdf", ".docx", ".txt", ".md"}:
        raise UnprocessableError("Choose a PDF, Word document, or UTF-8 text file.")
    data = await upload.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise UnprocessableError("Choose a non-empty document up to 3 MB.")
    if _gate.locked():
        raise ServiceUnavailableError("Document reading is busy. Try again shortly.")
    async with _gate:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "app.features.assistant.document_parser",
            suffix,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            async with asyncio.timeout(8):
                output, _ = await process.communicate(data)
        except TimeoutError:
            raise UnprocessableError("This document took too long to read. Try a shorter file.") from None
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
    if process.returncode != 0:
        raise UnprocessableError("Could not read this document. Check its format or password protection.")
    result = json.loads(output)
    if not any(page.strip() for page in result["pages"]):
        raise UnprocessableError("No selectable text found. Attach a photo for the image extraction tools.")
    return DocumentPreview(
        document=ChatDocument(name=name, pages=result["pages"]), truncated=result["truncated"]
    )
