"""Help & FAQ questions: studios ask, the Studio Slate team answers from the admin area."""

import uuid
from datetime import UTC, datetime
from typing import cast

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.notifications.service import notify
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.features.support import schemas
from app.features.support.models import SupportQuestion
from app.integrations.messaging import get_email_sender

log = structlog.get_logger(__name__)

ASKS_PER_DAY = 10


def _out(q: SupportQuestion) -> schemas.QuestionOut:
    return schemas.QuestionOut(
        id=q.id,
        topic=cast(schemas.Topic, q.topic),
        question=q.question,
        status=cast(schemas.Status, q.status),
        answer=q.answer,
        answered_at=q.answered_at,
        created_at=q.created_at,
    )


async def _mail(to: str, subject: str, text: str) -> None:
    """Best effort: the question or answer is saved whatever happens to the email."""
    try:
        await get_email_sender().send(to=to, subject=subject, text=text, from_name="Studio Slate")
    except Exception as exc:
        log.warning("support_email_failed", error=type(exc).__name__)


async def ask(db: AsyncSession, ctx: StudioContext, data: schemas.QuestionIn) -> schemas.QuestionOut:
    """Any member may ask (no capability needed); capped per person per day."""
    await rate_limit.hit(f"support-ask:{ctx.user.id}", limit=ASKS_PER_DAY, window_seconds=86_400)
    q = SupportQuestion(
        studio_id=ctx.studio_id,
        asked_by=ctx.user.id,
        topic=data.topic,
        question=data.question,
        page=data.page,
        status="open",
    )
    db.add(q)
    audit.record(
        db,
        "support.asked",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="support_question",
        entity_id=None,
        data={"topic": data.topic},
    )
    await db.commit()
    await db.refresh(q)
    team = get_settings().support_email
    if team:
        await _mail(
            team,
            f"Help question from {ctx.studio.name} ({data.topic})",
            f"{data.question}\n\nPage: {data.page or '-'}\n"
            f"Answer it in the admin area: {get_settings().frontend_url}/admin?tab=support",
        )
    return _out(q)


async def mine(db: AsyncSession, ctx: StudioContext) -> list[schemas.QuestionOut]:
    """The studio's questions, newest first (everyone in the studio sees its answers)."""
    rows = await db.scalars(
        select(SupportQuestion)
        .where(SupportQuestion.studio_id == ctx.studio_id)
        .order_by(SupportQuestion.created_at.desc())
        .limit(50)
    )
    return [_out(q) for q in rows]


# --- platform admin ---------------------------------------------------------------------


async def admin_list(db: AsyncSession, status: schemas.Status | None) -> list[schemas.AdminQuestion]:
    query = (
        select(SupportQuestion, Studio.name, User.email, User.full_name)
        .join(Studio, Studio.id == SupportQuestion.studio_id)
        .outerjoin(User, User.id == SupportQuestion.asked_by)
        .order_by(SupportQuestion.created_at.desc())
        .limit(200)
    )
    if status:
        query = query.where(SupportQuestion.status == status)
    return [
        schemas.AdminQuestion(
            **_out(q).model_dump(),
            studio_id=q.studio_id,
            studio_name=studio_name,
            asked_by_email=email,
            asked_by_name=name,
            page=q.page,
        )
        for q, studio_name, email, name in await db.execute(query)
    ]


async def _question(db: AsyncSession, question_id: uuid.UUID) -> SupportQuestion:
    q = await db.get(SupportQuestion, question_id)
    if q is None:
        raise NotFoundError("Question not found.")
    return q


async def answer(
    db: AsyncSession, admin: User, question_id: uuid.UUID, data: schemas.AnswerIn
) -> schemas.QuestionOut:
    q = await _question(db, question_id)
    q.answer, q.status = data.answer, "answered"
    q.answered_at, q.answered_by = datetime.now(UTC), admin.id
    notify(
        db,
        q.studio_id,
        "support_answered",
        "Studio Slate answered your question",
        data.answer[:300],
        link="/help#asked",
    )
    audit.record(
        db,
        "support.answered",
        actor_user_id=admin.id,
        studio_id=q.studio_id,
        entity_type="support_question",
        entity_id=q.id,
        data={},
    )
    asker = await db.get(User, q.asked_by) if q.asked_by else None
    await db.commit()
    if asker is not None and asker.email:
        await _mail(
            asker.email,
            "Studio Slate answered your question",
            f"You asked:\n{q.question}\n\nOur answer:\n{data.answer}\n\n"
            f"See it in the app: {get_settings().frontend_url}/help#asked",
        )
    return _out(q)


async def set_status(
    db: AsyncSession, admin: User, question_id: uuid.UUID, data: schemas.StatusIn
) -> schemas.QuestionOut:
    q = await _question(db, question_id)
    q.status = data.status
    await db.commit()
    return _out(q)
