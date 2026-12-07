"""Studio assistant HTTP routes."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.core.errors import AppError
from app.features.assistant import service, speech
from app.features.assistant.models import AssistantExchange
from app.features.assistant.schemas import (
    ApplyInput,
    ChatInput,
    ChatResponse,
    ExchangeOut,
    SpeechLanguage,
    Transcript,
)
from app.features.auth.dependencies import CurrentSession, DbSession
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
async def history(ctx: CurrentStudio, db: DbSession, response: Response) -> list[AssistantExchange]:
    response.headers["Cache-Control"] = "private, no-store"
    rows = await db.scalars(
        select(AssistantExchange)
        .where(
            AssistantExchange.membership_id == ctx.membership.id,
            AssistantExchange.access_updated_at == ctx.membership.updated_at,
        )
        .order_by(AssistantExchange.id.desc())
        .limit(50)
    )
    return list(reversed(rows.all()))


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatInput, ctx: CurrentStudio, db: DbSession, auth: CurrentSession) -> ChatResponse:
    result = await service.chat(body, ctx, db, auth.session)
    if service.remember(db, ctx, body, result):
        await db.commit()
    return result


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

    work = asyncio.create_task(service.chat(body, ctx, db, auth.session, on_answer=on_answer))

    async def next_delta() -> str | None:
        """The next piece of the answer, or None once the work has finished and nothing is queued."""
        if not deltas.empty():
            return deltas.get_nowait()
        if work.done():
            return None
        waiting = asyncio.ensure_future(deltas.get())
        await asyncio.wait({work, waiting}, return_when=asyncio.FIRST_COMPLETED)
        if waiting.done():
            return waiting.result()
        waiting.cancel()
        return deltas.get_nowait() if not deltas.empty() else None

    try:
        first = await next_delta()
    except BaseException:
        work.cancel()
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
                if service.remember(db, ctx, body, result):
                    await db.commit()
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

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )


@router.post("/apply", response_model=ChatResponse)
async def apply(body: ApplyInput, ctx: CurrentStudio, db: DbSession, auth: CurrentSession) -> ChatResponse:
    return await service.apply(body, ctx, db, auth.session)
