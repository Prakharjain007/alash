"""Studio assistant HTTP routes."""

from fastapi import APIRouter

from app.features.assistant import service
from app.features.assistant.schemas import ApplyInput, ChatInput, ChatResponse
from app.features.auth.dependencies import DbSession
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatInput, ctx: CurrentStudio, db: DbSession) -> ChatResponse:
    return await service.chat(body, ctx, db)


@router.post("/apply", response_model=ChatResponse)
async def apply(body: ApplyInput, ctx: CurrentStudio, db: DbSession) -> ChatResponse:
    return await service.apply(body, ctx, db)
