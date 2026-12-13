"""Bounded model admission and low-cardinality latency measurements."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Literal

import structlog
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError

log = structlog.get_logger()
ready: bool | None = None
_gate: asyncio.Semaphore | None = None
_loop: asyncio.AbstractEventLoop | None = None
_failures = 0
_retry_at = 0.0
_last_failure_at = 0.0


@dataclass
class Timing:
    route: Literal["direct", "intent", "analysis", "legacy", "unknown"] = "direct"
    sql_ms: float = 0
    queue_ms: float = 0
    inference_ms: float = 0
    provider: str | None = None
    model: str | None = None
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


current_timing: ContextVar[Timing | None] = ContextVar("assistant_timing", default=None)


def record_usage(provider: str, model: str, input_tokens: object, output_tokens: object) -> None:
    timing = current_timing.get()
    if timing is None:
        return
    timing.provider = provider
    timing.model = model
    timing.model_calls += 1
    if type(input_tokens) is int and input_tokens >= 0:
        timing.input_tokens += input_tokens
    if type(output_tokens) is int and output_tokens >= 0:
        timing.output_tokens += output_tokens


def install_sql_timing(engine: Engine) -> None:
    if not event.contains(engine, "before_cursor_execute", _before_sql):
        event.listen(engine, "before_cursor_execute", _before_sql)
        event.listen(engine, "after_cursor_execute", _after_sql)


def _before_sql(
    conn: object, cursor: object, statement: str, parameters: object, context: Any, executemany: bool
) -> None:
    if current_timing.get() is not None:
        context._assistant_start = perf_counter()


def _after_sql(
    conn: object, cursor: object, statement: str, parameters: object, context: Any, executemany: bool
) -> None:
    timing = current_timing.get()
    started = getattr(context, "_assistant_start", None)
    if timing is not None and started is not None:
        timing.sql_ms += (perf_counter() - started) * 1000


@asynccontextmanager
async def inference() -> AsyncIterator[None]:
    global _gate, _loop, _failures, _retry_at, _last_failure_at
    if ready is False:
        raise ServiceUnavailableError(
            "The assistant model is warming up. Try again shortly.", code="assistant_warming"
        )
    if perf_counter() < _retry_at:
        raise ServiceUnavailableError(
            "The assistant model is temporarily unavailable. Try again shortly.", code="assistant_unavailable"
        )
    loop = asyncio.get_running_loop()
    if _gate is None or _loop is not loop:
        _gate = asyncio.Semaphore(get_settings().assistant_inference_concurrency)
        _loop = loop
    gate = _gate
    timing = current_timing.get()
    started = perf_counter()
    try:
        async with asyncio.timeout(2):
            await gate.acquire()
    except TimeoutError:
        raise ServiceUnavailableError(
            "The assistant model is busy. Try again shortly.", code="assistant_busy"
        ) from None
    finally:
        if timing:
            timing.queue_ms += (perf_counter() - started) * 1000
    inference_start = perf_counter()
    try:
        if perf_counter() < _retry_at:
            raise ServiceUnavailableError(
                "The assistant model is temporarily unavailable. Try again shortly.",
                code="assistant_unavailable",
            )
        yield
    except ServiceUnavailableError as failure:
        if failure.code == "assistant_unavailable" and perf_counter() >= _retry_at:
            now = perf_counter()
            _failures = _failures + 1 if now - _last_failure_at < 30 else 1
            _last_failure_at = now
            if _failures == 3:
                _retry_at = now + 15
                _failures = 0
                log.warning("assistant_model_circuit_open", retry_seconds=15)
        raise
    else:
        _failures = 0
    finally:
        if timing:
            timing.inference_ms += (perf_counter() - inference_start) * 1000
        gate.release()
