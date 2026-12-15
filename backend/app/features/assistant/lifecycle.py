"""Member-scoped transcript retention and durable assistant action reviews."""

import json
import re
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto, security
from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.features.assistant.models import AssistantAction, AssistantExchange, AssistantThread
from app.features.assistant.schemas import (
    ActionOut,
    ChatResponse,
    ExchangeOut,
    Proposal,
    ProposalChoice,
    ThreadUpdate,
)
from app.features.audit.models import AuditLog
from app.features.studios.dependencies import StudioContext

SENSITIVE_TEXT = re.compile(
    r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b"
    r"|(?<![\w-])(?:\+?\d[\s().-]?){9,18}\d(?![\w-])"
    r"|\b[A-Z]{5}\d{4}[A-Z]\b|\b\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]{3}\b"
    r"|\b(?:password|passcode|pin|otp|api[ _-]?key|access[ _-]?token)\s*(?:is\s+|[:=]\s*)[^\s,;]+",
    re.I,
)


def redact(text: str) -> str:
    return SENSITIVE_TEXT.sub("[redacted]", text)


def cutoff() -> datetime:
    return datetime.now(UTC) - timedelta(days=get_settings().assistant_history_retention_days)


def read_review(action: AssistantAction) -> dict[str, Any]:
    plaintext = crypto.decrypt(action.review) if action.review else None
    return json.loads(plaintext) if plaintext else {}


def remember_actions(db: AsyncSession, row: AssistantExchange, result: ChatResponse) -> None:
    proposals = [result.proposal] if result.proposal else [choice.proposal for choice in result.choices]
    if not proposals:
        return
    payload = security.verify_signed_payload(get_settings().secret_key.get_secret_value(), proposals[0].token)
    if not payload or not payload.get("tracked"):
        return
    action = AssistantAction(
        id=uuid.UUID(payload["proposal_id"]),
        exchange=row,
        summary=redact(proposals[0].summary),
        review=crypto.encrypt(
            json.dumps(
                {
                    "proposal": result.proposal.model_dump(mode="json") if result.proposal else None,
                    "choices": [choice.model_dump(mode="json") for choice in result.choices],
                }
            )
        ),
        expires_at=datetime.fromtimestamp(payload["exp"], UTC),
    )
    db.add(action)
    result.action_id = action.id


def scope(ctx: StudioContext, thread_id: uuid.UUID | None = None) -> tuple[ColumnElement[bool], ...]:
    return (
        AssistantExchange.membership_id == ctx.membership.id,
        AssistantExchange.access_updated_at == ctx.membership.updated_at,
        AssistantExchange.created_at >= cutoff(),
        AssistantExchange.thread_id == thread_id,
    )


def thread_scope(ctx: StudioContext) -> tuple[ColumnElement[bool], ...]:
    return (
        AssistantThread.membership_id == ctx.membership.id,
        AssistantThread.access_updated_at == ctx.membership.updated_at,
        AssistantThread.updated_at >= cutoff(),
    )


async def list_threads(db: AsyncSession, ctx: StudioContext) -> list[AssistantThread]:
    return list(
        await db.scalars(
            select(AssistantThread)
            .where(*thread_scope(ctx))
            .order_by(
                AssistantThread.pinned.desc(),
                AssistantThread.updated_at.desc(),
                AssistantThread.id.desc(),
            )
            .limit(200)
        )
    )


async def require_thread(
    db: AsyncSession,
    ctx: StudioContext,
    thread_id: uuid.UUID,
    *,
    lock: bool = False,
) -> AssistantThread:
    query = select(AssistantThread).where(AssistantThread.id == thread_id, *thread_scope(ctx))
    thread = await db.scalar(query.with_for_update() if lock else query)
    if thread is None:
        raise NotFoundError("Chat not found.")
    return thread


async def create_thread(db: AsyncSession, ctx: StudioContext) -> AssistantThread:
    thread = AssistantThread(
        membership_id=ctx.membership.id,
        access_updated_at=ctx.membership.updated_at,
        title="New chat",
    )
    db.add(thread)
    await db.commit()
    return thread


async def update_thread(
    db: AsyncSession, ctx: StudioContext, thread_id: uuid.UUID, body: ThreadUpdate
) -> AssistantThread:
    thread = await require_thread(db, ctx, thread_id, lock=True)
    if body.title is not None:
        thread.title = redact(body.title)[:100]
    if body.pinned is not None:
        thread.pinned = body.pinned
    if body.archived is not None:
        thread.archived = body.archived
        if body.archived:
            thread.pinned = False
    await db.commit()
    return thread


async def delete_thread(db: AsyncSession, ctx: StudioContext, thread_id: uuid.UUID) -> None:
    await db.delete(await require_thread(db, ctx, thread_id, lock=True))
    await db.commit()


def _action_view(action: AssistantAction, audit_id: uuid.UUID | None, *, include_review: bool) -> ActionOut:
    status = (
        "applied"
        if audit_id
        else action.terminal or ("expired" if action.expires_at <= datetime.now(UTC) else "pending")
    )
    review = read_review(action) if include_review and status == "pending" else None
    if include_review and status == "pending" and not review:
        status = "failed"
    return ActionOut(
        id=action.id,
        summary=action.summary,
        status=status,
        expires_at=action.expires_at,
        audit_id=audit_id,
        proposal=Proposal.model_validate(review["proposal"]) if review and review.get("proposal") else None,
        choices=[ProposalChoice.model_validate(choice) for choice in review.get("choices", [])]
        if review
        else [],
    )


async def history(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    before: uuid.UUID | None = None,
    include_review: bool = True,
    thread_id: uuid.UUID | None = None,
) -> list[ExchangeOut]:
    query = select(AssistantExchange).where(*scope(ctx, thread_id))
    if before:
        query = query.where(AssistantExchange.id < before)
    rows = (await db.scalars(query.order_by(AssistantExchange.id.desc()).limit(50))).all()
    if not rows:
        return []
    actions = await db.execute(
        select(AssistantAction, AuditLog.id)
        .outerjoin(AuditLog, AuditLog.id == AssistantAction.id)
        .where(AssistantAction.exchange_id.in_([row.id for row in rows]))
    )
    by_turn = {
        action.exchange_id: _action_view(action, audit_id, include_review=include_review)
        for action, audit_id in actions
    }
    return [
        ExchangeOut(
            id=row.id,
            question=redact(row.question),
            answer=redact(row.answer),
            feedback=row.feedback,
            links=row.links or [],
            route=row.route,
            actions=[by_turn[row.id]] if row.id in by_turn else [],
        )
        for row in rows
    ]


async def export_history(
    db: AsyncSession, ctx: StudioContext, thread_id: uuid.UUID | None = None
) -> AsyncIterator[str]:
    before = None
    while rows := await history(db, ctx, before=before, include_review=False, thread_id=thread_id):
        for row in rows:
            yield row.model_dump_json() + "\n"
        before = rows[-1].id
        await db.commit()


async def find_reply(db: AsyncSession, ctx: StudioContext, request_id: uuid.UUID) -> ChatResponse | None:
    row = (
        await db.execute(
            select(AssistantExchange, AssistantAction, AuditLog.id)
            .outerjoin(AssistantAction, AssistantAction.exchange_id == AssistantExchange.id)
            .outerjoin(AuditLog, AuditLog.id == AssistantAction.id)
            .where(
                AssistantExchange.request_id == request_id,
                AssistantExchange.membership_id == ctx.membership.id,
                AssistantExchange.access_updated_at == ctx.membership.updated_at,
                AssistantExchange.created_at >= cutoff(),
            )
        )
    ).one_or_none()
    if row is None:
        return None
    exchange, action, audit_id = row
    review = _action_view(action, audit_id, include_review=True) if action else None
    return ChatResponse(
        answer=redact(exchange.answer),
        links=exchange.links or [],
        route=exchange.route,
        exchange_id=exchange.id,
        action_id=action.id if action else None,
        proposal=review.proposal if review else None,
        choices=review.choices if review else [],
    )


async def clear_history(db: AsyncSession, ctx: StudioContext, thread_id: uuid.UUID | None = None) -> None:
    await db.execute(
        delete(AssistantExchange).where(
            AssistantExchange.membership_id == ctx.membership.id, AssistantExchange.thread_id == thread_id
        )
    )
    await db.commit()


async def feedback(db: AsyncSession, ctx: StudioContext, exchange_id: uuid.UUID, value: str | None) -> None:
    changed = await db.scalar(
        update(AssistantExchange)
        .where(
            AssistantExchange.id == exchange_id,
            AssistantExchange.membership_id == ctx.membership.id,
            AssistantExchange.access_updated_at == ctx.membership.updated_at,
            AssistantExchange.created_at >= cutoff(),
        )
        .values(feedback=value)
        .returning(AssistantExchange.id)
    )
    if changed is None:
        raise NotFoundError("Reply not found.")
    await db.commit()


async def locked_action(db: AsyncSession, ctx: StudioContext, action_id: uuid.UUID) -> AssistantAction:
    row = (
        await db.execute(
            select(AssistantAction, AssistantExchange.access_updated_at)
            .join(AssistantExchange, AssistantExchange.id == AssistantAction.exchange_id)
            .where(AssistantAction.id == action_id, AssistantExchange.membership_id == ctx.membership.id)
            .with_for_update(of=AssistantAction)
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("This proposal is invalid or has expired.")
    action, revision = row
    if revision != ctx.membership.updated_at:
        raise ForbiddenError("Studio access changed. Ask for a new proposal.")
    if await db.get(AuditLog, action.id):
        raise ConflictError("This proposal was already applied.", code="assistant_stale")
    if action.expires_at <= datetime.now(UTC) or action.terminal or not action.review:
        raise ConflictError("This proposal is no longer pending.", code="assistant_stale")
    return action


async def discard(db: AsyncSession, ctx: StudioContext, action_id: uuid.UUID) -> None:
    action = await locked_action(db, ctx, action_id)
    action.terminal = "discarded"
    action.review = None
    await db.commit()


async def finish(db: AsyncSession, action_id: uuid.UUID, *, failure: bool = False) -> None:
    query = update(AssistantAction).where(AssistantAction.id == action_id, AssistantAction.terminal.is_(None))
    if failure:
        query = query.where(~select(AuditLog.id).where(AuditLog.id == action_id).exists())
    await db.execute(query.values(review=None, **({"terminal": "failed"} if failure else {})))
    await db.commit()


async def purge(db: AsyncSession) -> None:
    await db.execute(
        update(AssistantAction)
        .where(AssistantAction.expires_at < datetime.now(UTC), AssistantAction.review.is_not(None))
        .values(review=None)
    )
    await db.execute(delete(AssistantExchange).where(AssistantExchange.created_at < cutoff()))
    await db.execute(delete(AssistantThread).where(AssistantThread.updated_at < cutoff()))
