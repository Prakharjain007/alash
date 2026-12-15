"""The only way feature code starts background work (ADR 0003).

- Production: the job is stored in the Procrastinate queue and run by a worker process.
- JOBS_EAGER=true (development, tests): the handler runs in the same process, so no worker is
  needed locally. Failures are logged, as a worker would, not raised to the caller. Tests wait for
  it inside the request; with JOBS_EAGER_BACKGROUND=true (development) it runs in the background,
  a few at a time, so requests like "upload complete" return at once, as they do with a worker.

Handlers are plain async functions in feature modules, referenced by name so this module never
imports feature code at load time. Job arguments must never contain secrets.
"""

import asyncio
import contextlib
import importlib
from collections.abc import Awaitable, Callable
from typing import Any

import structlog

from app.core.config import get_settings

log = structlog.get_logger(__name__)

# task name -> (module:function, queue, retry attempts)
HANDLERS: dict[str, tuple[str, str, int]] = {
    "media.process_photo": ("app.features.media.processing:process_photo", "media", 5),
    "media.import_from_drive": ("app.features.media.drive:import_from_drive", "media", 5),
    "faces.detect_photo": ("app.features.faces.service:detect_photo", "ai", 5),
    "faces.regroup_event": ("app.features.faces.service:regroup_event", "ai", 3),
    "notifications.deliver": ("app.features.notifications.service:deliver", "notifications", 5),
    "gallery.build_zip": ("app.features.gallery.zips:build_zip", "media", 3),
    "gallery.drive_links": ("app.features.gallery.drive_links:prepare", "media", 3),
    "selection.export_to_drive": ("app.features.gallery.exports:export_selection", "media", 5),
    "selection.cleanup_export": ("app.features.gallery.exports:cleanup_export", "media", 5),
    "subscriptions.cancel_replaced": ("app.features.subscriptions.service:cancel_replaced", "default", 10),
}


def resolve(name: str) -> Callable[..., Awaitable[None]]:
    module_name, func_name = HANDLERS[name][0].split(":")
    handler: Callable[..., Awaitable[None]] = getattr(importlib.import_module(module_name), func_name)
    return handler


_background: set[asyncio.Task[None]] = set()
_background_locks: set[str] = set()
_slots: tuple[asyncio.AbstractEventLoop, asyncio.Semaphore] | None = None


async def _run_eager(name: str, kwargs: dict[str, Any]) -> None:
    try:
        await resolve(name)(**kwargs)
    except Exception:  # a worker would log and retry; eager mode logs and moves on
        log.exception("eager_job_failed", job=name)


async def _run_background(name: str, lock: str | None, kwargs: dict[str, Any]) -> None:
    global _slots
    loop = asyncio.get_running_loop()
    if _slots is None or _slots[0] is not loop:
        _slots = (loop, asyncio.Semaphore(max(1, get_settings().jobs_eager_concurrency)))
    started = False
    try:
        async with _slots[1]:  # like a worker's concurrency: bounded CPU and DB connections
            started = True
            if lock:  # as in Procrastinate, the lock only stops duplicates while the job waits
                _background_locks.discard(lock)
            await _run_eager(name, kwargs)
    finally:
        if lock and not started:  # cancelled while waiting
            _background_locks.discard(lock)


async def drain_background() -> None:
    """Waits for background eager jobs, including any they start (tests and shutdown)."""
    while _background:
        await asyncio.gather(*list(_background), return_exceptions=True)


async def enqueue(name: str, *, lock: str | None = None, **kwargs: Any) -> None:
    """Schedules `name(**kwargs)`. `lock` prevents two queued jobs for the same resource."""
    if name not in HANDLERS:
        raise KeyError(f"unknown job {name}")
    settings = get_settings()
    if settings.jobs_eager and settings.jobs_eager_background:
        if lock:
            if lock in _background_locks:
                return  # the same job is already waiting
            _background_locks.add(lock)
        task = asyncio.create_task(_run_background(name, lock, kwargs))
        _background.add(task)
        task.add_done_callback(_background.discard)
        return
    if settings.jobs_eager:
        await _run_eager(name, kwargs)
        return
    from procrastinate.exceptions import AlreadyEnqueued

    from app.jobs.app import job_app

    # the same job already waiting in the queue is what the lock is for, not an error
    with contextlib.suppress(AlreadyEnqueued):
        await job_app.configure_task(name=name, queueing_lock=lock, queue=HANDLERS[name][1]).defer_async(
            **kwargs
        )
