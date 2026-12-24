"""How fast can this internet line put files into Google Drive, and with which settings?

Sends random bytes (never photos) to a spare Google account that is already connected in the app
(Settings, Google Drive), into one new folder, and deletes that folder at the end. Nothing else in the
Drive is touched. About 6 minutes and, at 100 Mbps, about 4 GB of data; `--seconds 15` uses less.

    uv run python scripts/drive_upload_bench.py --account spare@gmail.com

It answers two questions:
1. How many files at once, and which file and chunk size, fill the line.
2. When a chunk is cut off midway, does Google keep the part that arrived? If yes, chunks can be
   bigger than 16 MB without losing more to a dropped connection.
"""

import argparse
import asyncio
import contextlib
import os
import re
import sys
import time
from collections.abc import AsyncIterator, Callable
from itertools import count
from pathlib import Path

import httpx
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.database.models  # noqa: F401  (all tables, so relationships resolve)
from app.core import crypto
from app.core.config import get_settings
from app.database.session import init_engine, session_factory
from app.features.media.models import DriveConnection
from app.integrations import google_drive

MB = 1024 * 1024
PIECE = 64 * 1024
# (files at once, file size, chunk size), in MB
SETTINGS = [(1, 25, 16), (3, 25, 16), (6, 25, 16), (12, 25, 16), (6, 25, 64), (6, 8, 16), (12, 8, 16)]


async def body(
    data: memoryview, moved: Callable[[int], None], stop_after: int | None
) -> AsyncIterator[bytes]:
    for at in range(0, len(data), PIECE):
        if stop_after is not None and at >= stop_after:
            raise ConnectionAbortedError("cut on purpose")
        piece = bytes(data[at : at + PIECE])
        yield piece
        moved(len(piece))


async def put(
    http: httpx.AsyncClient,
    url: str,
    data: memoryview,
    start: int,
    chunk: int,
    moved: Callable[[int], None] = lambda n: None,
    stop_after: int | None = None,
) -> httpx.Response:
    end = min(start + chunk, len(data))
    headers = {"Content-Range": f"bytes {start}-{end - 1}/{len(data)}", "Content-Length": str(end - start)}
    return await http.put(url, content=body(data[start:end], moved, stop_after), headers=headers)


async def measure(
    drive: google_drive.DriveClient, folder: str, files: int, size: int, chunk: int, seconds: float
) -> None:
    data = memoryview(os.urandom(size * MB))
    sent: list[tuple[float, int]] = []
    done = 0
    refused: dict[str, int] = {}
    names = count()
    limits = httpx.Limits(max_connections=files, max_keepalive_connections=files)

    async def sender(http: httpx.AsyncClient) -> None:
        nonlocal done
        while True:
            try:
                url = await drive.start_upload(
                    name=f"bench-{files}-{size}-{chunk}-{next(names)}.bin",
                    parent=folder,
                    content_type="application/octet-stream",
                    size=len(data),
                )
                at = 0
                while at < len(data):
                    reply = await put(
                        http, url, data, at, chunk * MB, lambda n: sent.append((time.perf_counter(), n))
                    )
                    if reply.status_code not in (200, 201, 308):
                        refused[str(reply.status_code)] = refused.get(str(reply.status_code), 0) + 1
                        break
                    at = min(at + chunk * MB, len(data))
                else:
                    done += 1
            except (httpx.HTTPError, google_drive.DriveTransientError, google_drive.DriveQuotaError) as exc:
                name = type(exc).__name__
                refused[name] = refused.get(name, 0) + 1
                await asyncio.sleep(1)

    began = time.perf_counter()
    async with httpx.AsyncClient(timeout=120, limits=limits) as http:
        senders = [asyncio.create_task(sender(http)) for _ in range(files)]
        await asyncio.sleep(seconds)
        for task in senders:
            task.cancel()
        await asyncio.gather(*senders, return_exceptions=True)
    # the first fifth is connections opening and buffers filling
    since = began + seconds / 5
    mbps = sum(n for at, n in sent if at >= since) * 8 / (seconds * 4 / 5) / 1e6
    print(
        f"{files:>5}  {size:>4} MB  {chunk:>5} MB  {mbps:>7.0f} Mbps  {done / seconds:>5.1f}/s"
        f"  {refused or 'none'}",
        flush=True,
    )


async def cut_midway(drive: google_drive.DriveClient, folder: str) -> None:
    data = memoryview(os.urandom(48 * MB))
    url = await drive.start_upload(
        name="bench-cut.bin", parent=folder, content_type="application/octet-stream", size=len(data)
    )
    async with httpx.AsyncClient(timeout=120) as http:
        with contextlib.suppress(ConnectionAbortedError, httpx.HTTPError):
            await put(http, url, data, 0, 64 * MB, stop_after=30 * MB)
        await asyncio.sleep(5)
        reply = await http.put(url, headers={"Content-Range": f"bytes */{len(data)}", "Content-Length": "0"})
        got = re.fullmatch(r"bytes=0-(\d+)", reply.headers.get("range", ""))
        kept = int(got[1]) + 1 if got else 0
        print(f"\nCut after 30 MB of a 48 MB chunk: Google kept {kept / MB:.1f} MB.")
        rest = await put(http, url, data, kept, 64 * MB)
        ok = rest.status_code in (200, 201)
        print(f"Sending the rest from there: {'worked' if ok else rest.status_code}.")
    print(
        "Google keeps a cut chunk: the 64 MB CHUNK_BYTES is safe."
        if kept >= 16 * MB
        else "A cut lost the whole chunk: lower CHUNK_BYTES to 16 MB."
    )


async def main() -> None:
    parser = argparse.ArgumentParser(description="Google Drive upload speed on this line (random bytes only)")
    parser.add_argument("--account", required=True, help="a spare Google account connected in the app")
    parser.add_argument("--seconds", type=float, default=45, help="per setting")
    args = parser.parse_args()

    settings = get_settings()
    init_engine(settings)
    async with session_factory()() as db:
        conn = await db.scalar(
            select(DriveConnection)
            .where(DriveConnection.google_email == args.account)
            .order_by(DriveConnection.updated_at.desc())  # several studios can hold it: newest sign-in
            .limit(1)
        )
    if conn is None or not conn.refresh_token_encrypted:
        sys.exit("That account isn't connected. Connect it in the app first: Settings, Google Drive.")

    async with google_drive.DriveClient(settings, crypto.decrypt(conn.refresh_token_encrypted)) as drive:
        try:
            folder = await drive.create_folder("Upload speed test (safe to delete)", None)
        except google_drive.DriveAuthError:
            sys.exit("Google no longer accepts this sign-in. Reconnect the account: Settings, Google Drive.")
        try:
            print("files  size     chunk       speed   finished  refused", flush=True)
            for files, size, chunk in SETTINGS:
                await measure(drive, folder, files, size, chunk, args.seconds)
            await cut_midway(drive, folder)
        finally:
            await drive.delete(folder)
            print("Test folder deleted from the Drive.")
    await google_drive.close_http()


if __name__ == "__main__":
    asyncio.run(main())
