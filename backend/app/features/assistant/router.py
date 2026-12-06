"""Studio assistant HTTP routes."""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.features.assistant import service, speech
from app.features.assistant.schemas import ApplyInput, ChatInput, ChatResponse, SpeechLanguage, Transcript
from app.features.auth.dependencies import DbSession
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


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatInput, ctx: CurrentStudio, db: DbSession) -> ChatResponse:
    return await service.chat(body, ctx, db)


@router.post("/apply", response_model=ChatResponse)
async def apply(body: ApplyInput, ctx: CurrentStudio, db: DbSession) -> ChatResponse:
    return await service.apply(body, ctx, db)
