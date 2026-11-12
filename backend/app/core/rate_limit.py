"""Fixed-window rate limiting stored in PostgreSQL, so limits hold across every API process.

Each hit runs in its own short transaction, so a failed request (which rolls back its own
session) still counts toward the limit.
"""

import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import BigInteger, Integer, String, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, mapped_column
from starlette.datastructures import Headers
from starlette.types import Scope

from app.core.config import get_settings
from app.core.errors import RateLimitedError
from app.database.base import Base
from app.database.session import get_engine


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # unix seconds
    count: Mapped[int] = mapped_column(Integer, default=0)


async def hit(key: str, *, limit: int, window_seconds: int) -> int:
    """Counts one attempt for `key` and returns the window's count; raises RateLimitedError past
    `limit` in the window."""
    if not get_settings().rate_limit_enabled:
        return 0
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
    return int(count)


async def count(key: str, *, window_seconds: int) -> int:
    """This window's count for `key`, without adding to it."""
    if not get_settings().rate_limit_enabled:
        return 0
    _now, window_start = _window(window_seconds)
    async with get_engine().connect() as conn:
        value = await conn.scalar(
            select(RateLimitBucket.count).where(
                RateLimitBucket.key == key[:200], RateLimitBucket.window_start == window_start
            )
        )
    return int(value or 0)


# Set per request by RequestContextMiddleware, so services can throttle without a Request.
current_ip: ContextVar[str] = ContextVar("client_ip", default="unknown")


def _window(window_seconds: int) -> tuple[int, int]:
    now = int(time.time())
    return now, now - now % window_seconds


async def guard_lookups(scope: str, *, limit: int = 100, window_seconds: int = 3600) -> None:
    """Refuses every lookup from an IP that has already guessed `limit` wrong codes in the window,
    so short codes (6-digit event codes) can't be enumerated: valid and invalid codes look alike.
    The limit is generous because a venue's Wi-Fi or a mobile carrier's NAT puts many real guests
    behind one IP; at 100 guesses an hour, sweeping 900,000 codes from one IP takes about a year."""
    if not get_settings().rate_limit_enabled:
        return
    now, window_start = _window(window_seconds)
    async with get_engine().connect() as conn:
        count = await conn.scalar(
            select(RateLimitBucket.count).where(
                RateLimitBucket.key == f"{scope}:miss:{current_ip.get()}"[:200],
                RateLimitBucket.window_start == window_start,
            )
        )
    if (count or 0) >= limit:
        raise RateLimitedError(retry_after_seconds=window_start + window_seconds - now)


async def count_miss(scope: str, *, window_seconds: int = 3600) -> None:
    """Records one wrong code for this IP (checked by guard_lookups)."""
    await hit(f"{scope}:miss:{current_ip.get()}", limit=1_000_000, window_seconds=window_seconds)


def ip_from_scope(scope: Scope) -> str:
    """The real client address: the trusted edge header when configured (Cloudflare sets
    cf-connecting-ip itself, so clients can't forge it), else the socket peer."""
    header = get_settings().client_ip_header
    if header:
        value = Headers(scope=scope).get(header, "").strip()
        if value:
            return value[:64]
    client = scope.get("client")
    return str(client[0]) if client else "unknown"


def client_ip(request: Request) -> str:
    """Computed once per request by RequestContextMiddleware."""
    ip = request.scope.get("state", {}).get("client_ip")
    return str(ip) if ip else ip_from_scope(request.scope)


def limit_by_ip(scope: str, *, limit: int, window_seconds: int) -> Callable[[Request], Awaitable[None]]:
    """Dependency factory: limit an endpoint per client IP."""

    async def dependency(request: Request) -> None:
        await hit(f"{scope}:ip:{client_ip(request)}", limit=limit, window_seconds=window_seconds)

    return dependency


# Coarse per-IP ceilings on whole public routers live in process memory: no database round trip on
# every gallery request (the 4G path). Each API process counts on its own, which is fine for a
# ceiling; limits that must hold across processes (logins, OTPs, wrong codes) use `hit`.
_LOCAL: dict[tuple[str, int], int] = {}


def ceiling_by_ip(scope: str, *, limit: int, window_seconds: int) -> Callable[[Request], Awaitable[None]]:
    """Dependency factory: an in-memory per-IP request ceiling for a public router."""

    async def dependency(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        now, window_start = _window(window_seconds)
        if len(_LOCAL) > 50_000:  # drop finished windows so memory stays bounded
            for key in [k for k in _LOCAL if k[1] < window_start]:
                del _LOCAL[key]
        key = (f"{scope}:{client_ip(request)}", window_start)
        _LOCAL[key] = _LOCAL.get(key, 0) + 1
        if _LOCAL[key] > limit:
            raise RateLimitedError(retry_after_seconds=window_start + window_seconds - now)

    return dependency


async def purge_expired(older_than_seconds: int = 86_400) -> int:
    cutoff = int(datetime.now(UTC).timestamp()) - older_than_seconds
    async with get_engine().begin() as conn:
        result = await conn.execute(delete(RateLimitBucket).where(RateLimitBucket.window_start < cutoff))
    return result.rowcount or 0
