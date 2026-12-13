"""Studio assistant HTTP routes."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import suppress
from time import perf_counter
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import StreamingResponse

from app.core import rate_limit
from app.core.errors import AppError
from app.features.assistant import lifecycle, runtime, service, speech
from app.features.assistant.provider import AnswerSink
from app.features.assistant.schemas import (
    ApplyInput,
    BrowserTiming,
    ChatInput,
    ChatResponse,
    ExchangeOut,
    SpeechLanguage,
    Transcript,
)
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.auth.models import AuthSession
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/transcribe", response_model=Transcript)
async def transcribe(
    audio: Annotated[UploadFile, File()],
    ctx: CurrentStudio,
    db: DbSession,
    language: Annotated[SpeechLanguage, Form()] = "auto",
) -> Transcript:
    return await speech.transcribe(audio, language, ctx, db)


@router.get("/history", response_model=list[ExchangeOut])
async def history(ctx: CurrentStudio, db: DbSession, response: Response) -> list[ExchangeOut]:
    response.headers["Cache-Control"] = "private, no-store"
    return list(reversed(await lifecycle.history(db, ctx)))


@router.get("/history/export", response_class=StreamingResponse)
async def export(ctx: CurrentStudio, db: DbSession) -> StreamingResponse:
    return StreamingResponse(
        lifecycle.export_history(db, ctx),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": 'attachment; filename="slate-assistant-history.ndjson"',
        },
    )


@router.delete("/history", status_code=204)
async def clear(ctx: CurrentStudio, db: DbSession) -> Response:
    await lifecycle.clear_history(db, ctx)
    return Response(status_code=204)


@router.delete("/actions/{action_id}", status_code=204)
async def discard(action_id: UUID, ctx: CurrentStudio, db: DbSession) -> Response:
    await lifecycle.discard(db, ctx, action_id)
    return Response(status_code=204)


@router.post("/timing", status_code=204)
async def timing(body: BrowserTiming, ctx: CurrentStudio) -> Response:
    await rate_limit.hit(f"assistant-timing:{ctx.user.id}", limit=25, window_seconds=60)
    runtime.log.info("assistant_browser_timing", route=body.route, duration_ms=round(body.duration_ms, 1))
    return Response(status_code=204)


async def _reply(
    body: ChatInput,
    ctx: CurrentStudio,
    db: DbSession,
    session: AuthSession,
    *,
    on_answer: AnswerSink | None = None,
) -> ChatResponse:
    started = perf_counter()
    timings = runtime.Timing()
    token = runtime.current_timing.set(timings)
    status = "error"
    try:
        body = await service.with_image_facts(body, ctx)
        result = await service.chat(body, ctx, db, session, on_answer=on_answer)
        if service.remember(db, ctx, body, result):
            await db.commit()
        result.route = timings.route
        status = "ok"
        return result
    finally:
        runtime.log.info(
            "assistant_server_timing",
            route=timings.route,
            result=status,
            model_ready=runtime.ready,
            duration_ms=round((perf_counter() - started) * 1000, 1),
            sql_ms=round(timings.sql_ms, 1),
            queue_ms=round(timings.queue_ms, 1),
            inference_ms=round(timings.inference_ms, 1),
        )
        runtime.current_timing.reset(token)


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatInput, ctx: CurrentStudio, db: DbSession, auth: CurrentSession) -> ChatResponse:
    return await _reply(body, ctx, db, auth.session)


def _event(name: str, data: object) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {name}\ndata: {payload}\n\n"


@router.post(
    "/chat/stream",
    response_class=StreamingResponse,
    responses={
        200: {
            "description": (
                "Server-sent events: `delta` ({text}) while the answer is written, then one `done` "
                "(a ChatResponse) or one `error` ({status, code, message})."
            ),
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        }
    },
)
async def chat_stream(
    body: ChatInput, ctx: CurrentStudio, db: DbSession, auth: CurrentSession
) -> StreamingResponse:
    """The chat route, streamed. Errors before the first words arrive as ordinary JSON errors (429, 503
    `assistant_unavailable`, ...); later ones arrive as an `error` event."""
    deltas: asyncio.Queue[str] = asyncio.Queue()

    async def on_answer(text: str) -> None:
        deltas.put_nowait(text)

    work = asyncio.create_task(_reply(body, ctx, db, auth.session, on_answer=on_answer))

    async def next_delta() -> str | None:
        """The next piece of the answer, or None once the work has finished and nothing is queued."""
        if not deltas.empty():
            return deltas.get_nowait()
        if work.done():
            return None
        waiting = asyncio.ensure_future(deltas.get())
        try:
            await asyncio.wait({work, waiting}, return_when=asyncio.FIRST_COMPLETED)
            if waiting.done():
                return waiting.result()
        finally:
            if not waiting.done():
                waiting.cancel()
        return deltas.get_nowait() if not deltas.empty() else None

    try:
        first = await next_delta()
    except BaseException:
        work.cancel()
        with suppress(asyncio.CancelledError, AppError):
            await work
        raise
    if first is None:
        # Finished (or failed) before writing anything: answer like the JSON route would.
        work.result()

    async def events() -> AsyncIterator[str]:
        try:
            piece = first
            while piece is not None:
                yield _event("delta", {"text": piece})
                piece = await next_delta()
            try:
                result = work.result()
            except AppError as error:
                yield _event(
                    "error", {"status": error.status_code, "code": error.code, "message": error.message}
                )
                return
            yield _event("done", result.model_dump(mode="json"))
        finally:
            # The person pressed Stop or left: stop paying for an answer nobody will read.
            if not work.done():
                work.cancel()
            with suppress(asyncio.CancelledError, AppError):
                await work

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )


@router.post("/apply", response_model=ChatResponse)
async def apply(body: ApplyInput, ctx: CurrentStudio, db: DbSession, auth: CurrentSession) -> ChatResponse:
    return await service.apply(body, ctx, db, auth.session)
