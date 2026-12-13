"""Studio assistant HTTP routes."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import suppress
from datetime import UTC, datetime
from time import perf_counter
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError

from app.core import rate_limit
from app.core.errors import AppError, ConflictError, NotFoundError
from app.features.assistant import check_in, documents, lifecycle, preferences, runtime, service, speech
from app.features.assistant.models import AssistantThread
from app.features.assistant.provider import ASSISTANT_PROMPT_REVISION, AnswerSink
from app.features.assistant.schemas import (
    ApplyInput,
    AssistantPreferences,
    BrowserTiming,
    ChatInput,
    ChatResponse,
    CheckInItem,
    DocumentPreview,
    ExchangeOut,
    ReplyFeedback,
    SpeechLanguage,
    ThreadOut,
    ThreadUpdate,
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


@router.get("/preferences", response_model=AssistantPreferences)
async def get_preferences(ctx: CurrentStudio, db: DbSession, response: Response) -> AssistantPreferences:
    response.headers["Cache-Control"] = "private, no-store"
    return await preferences.get(db, ctx)


@router.put("/preferences", response_model=AssistantPreferences)
async def update_preferences(
    body: AssistantPreferences, ctx: CurrentStudio, db: DbSession
) -> AssistantPreferences:
    await rate_limit.hit(f"assistant-preferences:{ctx.user.id}", limit=30, window_seconds=60)
    return await preferences.save(db, ctx, body)


@router.get("/check-in", response_model=list[CheckInItem])
async def studio_check_in(ctx: CurrentStudio, db: DbSession, response: Response) -> list[CheckInItem]:
    response.headers["Cache-Control"] = "private, no-store"
    if not (await preferences.get(db, ctx)).studio_check_in:
        return []
    return await check_in.check_in(db, ctx)


@router.post("/documents/preview", response_model=DocumentPreview)
async def preview_document(
    file: Annotated[UploadFile, File()], ctx: CurrentStudio, response: Response
) -> DocumentPreview:
    await rate_limit.hit(f"assistant-document:{ctx.user.id}", limit=6, window_seconds=60)
    response.headers["Cache-Control"] = "private, no-store"
    return await documents.preview(file)


@router.get("/replies/{request_id}", response_model=ChatResponse)
async def recover(request_id: UUID, ctx: CurrentStudio, db: DbSession, response: Response) -> ChatResponse:
    await rate_limit.hit(f"assistant-recover:{ctx.user.id}", limit=30, window_seconds=60)
    response.headers["Cache-Control"] = "private, no-store"
    reply = await lifecycle.find_reply(db, ctx, request_id)
    if reply is None:
        raise NotFoundError("Reply is still running or could not be recovered.")
    return reply


@router.get("/history", response_model=list[ExchangeOut])
async def history(
    ctx: CurrentStudio, db: DbSession, response: Response, thread_id: UUID | None = None
) -> list[ExchangeOut]:
    response.headers["Cache-Control"] = "private, no-store"
    if thread_id:
        await lifecycle.require_thread(db, ctx, thread_id)
    return list(reversed(await lifecycle.history(db, ctx, thread_id=thread_id)))


@router.get("/history/export", response_class=StreamingResponse)
async def export(ctx: CurrentStudio, db: DbSession, thread_id: UUID | None = None) -> StreamingResponse:
    if thread_id:
        await lifecycle.require_thread(db, ctx, thread_id)
    return StreamingResponse(
        lifecycle.export_history(db, ctx, thread_id),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": 'attachment; filename="slate-assistant-history.ndjson"',
        },
    )


@router.delete("/history", status_code=204)
async def clear(ctx: CurrentStudio, db: DbSession, thread_id: UUID | None = None) -> Response:
    if thread_id:
        await lifecycle.require_thread(db, ctx, thread_id)
    await lifecycle.clear_history(db, ctx, thread_id)
    return Response(status_code=204)


@router.get("/threads", response_model=list[ThreadOut])
async def threads(ctx: CurrentStudio, db: DbSession, response: Response) -> list[AssistantThread]:
    response.headers["Cache-Control"] = "private, no-store"
    return await lifecycle.list_threads(db, ctx)


@router.post("/threads", response_model=ThreadOut, status_code=201)
async def new_thread(ctx: CurrentStudio, db: DbSession) -> AssistantThread:
    await rate_limit.hit(f"assistant-threads:{ctx.user.id}", limit=15, window_seconds=60)
    return await lifecycle.create_thread(db, ctx)


@router.patch("/threads/{thread_id}", response_model=ThreadOut)
async def edit_thread(
    thread_id: UUID, body: ThreadUpdate, ctx: CurrentStudio, db: DbSession
) -> AssistantThread:
    return await lifecycle.update_thread(db, ctx, thread_id, body)


@router.delete("/threads/{thread_id}", status_code=204)
async def remove_thread(thread_id: UUID, ctx: CurrentStudio, db: DbSession) -> Response:
    await lifecycle.delete_thread(db, ctx, thread_id)
    return Response(status_code=204)


@router.put("/history/{exchange_id}/feedback", status_code=204)
async def set_feedback(exchange_id: UUID, body: ReplyFeedback, ctx: CurrentStudio, db: DbSession) -> Response:
    await rate_limit.hit(f"assistant-feedback:{ctx.user.id}", limit=30, window_seconds=60)
    await lifecycle.feedback(db, ctx, exchange_id, body.value)
    runtime.log.info("assistant_reply_feedback", value=body.value)
    return Response(status_code=204)


@router.delete("/actions/{action_id}", status_code=204)
async def discard(action_id: UUID, ctx: CurrentStudio, db: DbSession) -> Response:
    await lifecycle.discard(db, ctx, action_id)
    return Response(status_code=204)


@router.post("/timing", status_code=204)
async def timing(body: BrowserTiming, ctx: CurrentStudio) -> Response:
    await rate_limit.hit(f"assistant-timing:{ctx.user.id}", limit=25, window_seconds=60)
    runtime.log.info(
        "assistant_browser_timing",
        route=body.route,
        duration_ms=round(body.duration_ms, 1),
        first_token_ms=body.first_token_ms,
    )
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
    studio_id = str(ctx.studio_id)
    conversation_id = str(body.thread_id or ctx.membership.id)
    first_token_ms: float | None = None

    async def track_answer(piece: str) -> None:
        nonlocal first_token_ms
        if not on_answer:
            return
        if first_token_ms is None and piece:
            first_token_ms = round((perf_counter() - started) * 1000, 1)
        await on_answer(piece)

    try:
        if body.request_id and (recovered := await lifecycle.find_reply(db, ctx, body.request_id)):
            timings.route = recovered.route or "direct"
            status = "ok"
            return recovered
        body = await service.with_image_facts(body, ctx)
        result = await service.chat(body, ctx, db, session, on_answer=track_answer if on_answer else None)
        result.route = timings.route
        if body.thread_id is not None:
            thread = await lifecycle.require_thread(db, ctx, body.thread_id, lock=True)
            thread.updated_at = datetime.now(UTC)
        if service.remember(db, ctx, body, result):
            try:
                await db.commit()
            except IntegrityError as error:
                cause = getattr(error.orig, "__cause__", None)
                if getattr(cause, "constraint_name", None) != "ix_assistant_exchanges_member_request":
                    raise
                await db.rollback()
                raise ConflictError("This reply was already saved.", code="assistant_reply_saved") from None
        status = "ok"
        return result
    finally:
        runtime.log.info(
            "assistant_server_timing",
            route=timings.route,
            result=status,
            model_ready=runtime.ready,
            studio_id=studio_id,
            conversation_id=conversation_id,
            provider=timings.provider,
            prompt_revision=ASSISTANT_PROMPT_REVISION if timings.model_calls else None,
            model=timings.model,
            model_calls=timings.model_calls,
            input_tokens=timings.input_tokens,
            output_tokens=timings.output_tokens,
            duration_ms=round((perf_counter() - started) * 1000, 1),
            first_token_ms=first_token_ms,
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
            if body.request_id and result.exchange_id:
                yield f"id: {body.request_id}\n" + _event("done", result.model_dump(mode="json"))
            else:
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
