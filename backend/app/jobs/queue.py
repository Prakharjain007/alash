"""The only way feature code starts background work (ADR 0003).

- Production: the job is stored in the Procrastinate queue and run by a worker process.
- JOBS_EAGER=true (development, tests): the handler runs immediately in the same process, so
  no worker is needed locally. Failures are logged, as a worker would, not raised to the caller.

Handlers are plain async functions in feature modules, referenced by name so this module never
imports feature code at load time. Job arguments must never contain secrets.
"""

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
    "media.forward_to_drive": ("app.features.media.drive:forward_to_drive", "media", 10),
    "media.import_from_drive": ("app.features.media.drive:import_from_drive", "media", 5),
    "faces.detect_photo": ("app.features.faces.service:detect_photo", "ai", 5),
    "faces.regroup_event": ("app.features.faces.service:regroup_event", "ai", 3),
    "notifications.deliver": ("app.features.notifications.service:deliver", "notifications", 5),
    "gallery.build_zip": ("app.features.gallery.zips:build_zip", "media", 3),
    "selection.export_to_drive": ("app.features.gallery.exports:export_selection", "media", 5),
}


def resolve(name: str) -> Callable[..., Awaitable[None]]:
    module_name, func_name = HANDLERS[name][0].split(":")
    handler: Callable[..., Awaitable[None]] = getattr(importlib.import_module(module_name), func_name)
    return handler


async def enqueue(name: str, *, lock: str | None = None, **kwargs: Any) -> None:
    """Schedules `name(**kwargs)`. `lock` prevents two queued jobs for the same resource."""
    if name not in HANDLERS:
        raise KeyError(f"unknown job {name}")
    if get_settings().jobs_eager:
        try:
            await resolve(name)(**kwargs)
        except Exception:  # a worker would log and retry; eager mode logs and moves on
            log.exception("eager_job_failed", job=name)
        return
    from procrastinate.exceptions import AlreadyEnqueued

    from app.jobs.app import job_app

    # the same job already waiting in the queue is what the lock is for, not an error
    with contextlib.suppress(AlreadyEnqueued):
        await job_app.configure_task(name=name, queueing_lock=lock, queue=HANDLERS[name][1]).defer_async(
            **kwargs
        )
