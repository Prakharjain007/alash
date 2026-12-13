import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.features.admin.router import Admin, require_admin
from app.features.auth.dependencies import DbSession
from app.features.studios.dependencies import CurrentStudio
from app.features.support import schemas, service

router = APIRouter(prefix="/support", tags=["support"])


@router.post("/questions", response_model=schemas.QuestionOut, status_code=status.HTTP_201_CREATED)
async def ask(data: schemas.QuestionIn, ctx: CurrentStudio, db: DbSession) -> schemas.QuestionOut:
    return await service.ask(db, ctx, data)


@router.get("/questions", response_model=list[schemas.QuestionOut])
async def mine(ctx: CurrentStudio, db: DbSession) -> list[schemas.QuestionOut]:
    return await service.mine(db, ctx)


admin_router = APIRouter(prefix="/admin/support", tags=["admin"], dependencies=[Depends(require_admin)])


@admin_router.get("", response_model=list[schemas.AdminQuestion])
async def admin_list(
    _: Admin, db: DbSession, status: Annotated[schemas.Status | None, Query()] = None
) -> list[schemas.AdminQuestion]:
    return await service.admin_list(db, status)


@admin_router.post("/{question_id}/answer", response_model=schemas.QuestionOut)
async def answer(
    question_id: uuid.UUID, data: schemas.AnswerIn, admin: Admin, db: DbSession
) -> schemas.QuestionOut:
    return await service.answer(db, admin, question_id, data)


@admin_router.patch("/{question_id}", response_model=schemas.QuestionOut)
async def set_status(
    question_id: uuid.UUID, data: schemas.StatusIn, admin: Admin, db: DbSession
) -> schemas.QuestionOut:
    return await service.set_status(db, admin, question_id, data)
