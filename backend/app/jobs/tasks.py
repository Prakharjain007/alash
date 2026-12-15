"""Procrastinate task definitions. Bodies are thin: they call the handlers registered in
`app.jobs.queue.HANDLERS`, which are tested directly (eager mode).

Job arguments are stored in the queue table, so they never contain secrets (tokens, OTP codes,
passwords). Pass IDs and load data inside the handler.
"""

from typing import Any

import procrastinate
import structlog

from app.core import rate_limit
from app.core.config import get_settings
from app.database.session import init_engine, session_factory
from app.features.assistant.lifecycle import purge as purge_assistant_history
from app.features.auth import service as auth_service
from app.jobs.app import job_app
from app.jobs.queue import HANDLERS, resolve

log = structlog.get_logger(__name__)


def _register(name: str, queue: str, attempts: int) -> None:
    async def run(**kwargs: Any) -> None:
        init_engine(get_settings())
        await resolve(name)(**kwargs)

    run.__name__ = name.replace(".", "_")
    job_app.task(
        name=name,
        queue=queue,
        retry=procrastinate.RetryStrategy(max_attempts=attempts, exponential_wait=30),
    )(run)


for _name, (_target, _queue, _attempts) in HANDLERS.items():
    _register(_name, _queue, _attempts)


@job_app.periodic(cron="17 3 * * *")  # daily, 03:17 UTC
@job_app.task(
    name="maintenance.purge_expired_auth_data",
    queue="default",
    queueing_lock="purge_expired_auth_data",
    retry=procrastinate.RetryStrategy(max_attempts=3, exponential_wait=30),
)
async def purge_expired_auth_data(timestamp: int) -> None:
    init_engine(get_settings())
    async with session_factory()() as db:
        removed = await auth_service.purge_expired(db)
        await purge_assistant_history(db)
        await db.commit()
    buckets = await rate_limit.purge_expired()
    log.info("purged_expired_auth_data", timestamp=timestamp, rate_limit_buckets=buckets, **removed)


@job_app.periodic(cron="*/30 * * * *")  # every 30 minutes
@job_app.task(name="maintenance.recheck_full_drives", queue="media", queueing_lock="recheck_full_drives")
async def recheck_full_drives(timestamp: int) -> None:
    """Asks Google whether full Drives have room again, so uploads can use them once more."""
    init_engine(get_settings())
    from app.features.media.drive import recheck_full

    await recheck_full()


@job_app.periodic(cron="7 * * * *")  # hourly
@job_app.task(name="maintenance.hourly", queue="default", queueing_lock="maintenance_hourly")
async def hourly_maintenance(timestamp: int) -> None:
    """Selection reminders, expiry clean-up and other time-based work."""
    init_engine(get_settings())
    from app.features.maintenance import run_hourly

    await run_hourly()
