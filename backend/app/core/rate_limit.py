"""Fixed-window rate limiting stored in PostgreSQL, so limits hold across every API process.

Each hit runs in its own short transaction, so a failed request (which rolls back its own
session) still counts toward the limit.
"""

import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import BigInteger, Integer, String, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.core.errors import RateLimitedError
from app.database.base import Base
from app.database.session import get_engine


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # unix seconds
    count: Mapped[int] = mapped_column(Integer, default=0)


async def hit(key: str, *, limit: int, window_seconds: int) -> None:
    """Counts one attempt for `key`; raises RateLimitedError past `limit` in the window."""
    if not get_settings().rate_limit_enabled:
        return
    now = int(time.time())
    window_start = now - now % window_seconds
    stmt = (
        insert(RateLimitBucket)
        .values(key=key[:200], window_start=window_start, count=1)
        .on_conflict_do_update(
            index_elements=["key", "window_start"],
            set_={"count": RateLimitBucket.count + 1},
        )
        .returning(RateLimitBucket.count)
    )
    async with get_engine().begin() as conn:
        count = (await conn.execute(stmt)).scalar_one()
    if count > limit:
        raise RateLimitedError(retry_after_seconds=window_start + window_seconds - now)


def client_ip(request: Request) -> str:
    # Uvicorn runs with --proxy-headers and a trusted --forwarded-allow-ips list in production,
    # so request.client is the real client address, not the load balancer.
    return request.client.host if request.client else "unknown"


def limit_by_ip(scope: str, *, limit: int, window_seconds: int) -> Callable[[Request], Awaitable[None]]:
    """Dependency factory: limit an endpoint per client IP."""

    async def dependency(request: Request) -> None:
        await hit(f"{scope}:ip:{client_ip(request)}", limit=limit, window_seconds=window_seconds)

    return dependency


async def purge_expired(older_than_seconds: int = 86_400) -> int:
    cutoff = int(datetime.now(UTC).timestamp()) - older_than_seconds
    async with get_engine().begin() as conn:
        result = await conn.execute(delete(RateLimitBucket).where(RateLimitBucket.window_start < cutoff))
    return result.rowcount or 0
