"""Studio assistant HTTP routes."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile
from sqlalchemy import select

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
    if body.message.strip() and body.message.strip().casefold().rstrip("?.") not in service.OVERDUE_QUESTIONS:
        db.add(
            AssistantExchange(
                membership_id=ctx.membership.id,
                access_updated_at=ctx.membership.updated_at,
                question=body.message,
                answer=result.answer,
            )
        )
        await db.commit()
    return result


@router.post("/apply", response_model=ChatResponse)
async def apply(body: ApplyInput, ctx: CurrentStudio, db: DbSession, auth: CurrentSession) -> ChatResponse:
    return await service.apply(body, ctx, db, auth.session)
