"""Outbound messages (WhatsApp, SMS, email) via the job queue, and in-app studio alerts."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

import structlog
from pydantic import BaseModel
from sqlalchemy import ColumnElement, and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.core.permissions import Capability
from app.database.session import session_factory
from app.features.notifications.models import MessageLog, Notification
from app.features.studios.dependencies import StudioContext
from app.integrations.messaging import SignedEmailSender, get_email_sender
from app.integrations.whatsapp import get_whatsapp
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)


def _mask(to: str) -> str:
    if "@" in to:
        name, domain = to.split("@", 1)
        return f"{name[:2]}***@{domain}"
    return f"***{to[-4:]}"


async def send(
    channel: str,
    to: str,
    template: str,
    params: list[str],
    *,
    studio_id: uuid.UUID | None = None,
    subject: str | None = None,
) -> bool:
    """Queues a message and says whether it was queued (False when its channel is switched off).
    Never pass secrets here: job arguments are stored."""
    if channel == "whatsapp" and not get_settings().whatsapp_enabled:
        log.info("whatsapp_off_skipped", template=template)
        return False
    await enqueue(
        "notifications.deliver",
        channel=channel,
        to=to,
        template=template,
        params=params,
        studio_id=str(studio_id) if studio_id else None,
        subject=subject,
    )
    return True


async def deliver(
    channel: str,
    to: str,
    template: str,
    params: list[str],
    studio_id: str | None = None,
    subject: str | None = None,
) -> None:
    """Job handler: sends one message and logs the outcome."""
    status, error = "sent", None
    try:
        if channel == "whatsapp":
            own = None
            if studio_id:
                from app.features.studios.models import Studio
                from app.features.studios.whatsapp_sender import sender_for

                async with session_factory()() as db:
                    own = sender_for(await db.get(Studio, uuid.UUID(studio_id)))
            await (own or get_whatsapp()).send_template(to=to, template=template, params=params)
        elif channel == "email":
            from app.integrations.whatsapp import TEMPLATES

            from_name, unbranded = None, False
            if studio_id:
                from app.features.studios.models import Studio

                async with session_factory()() as db:
                    studio = await db.get(Studio, uuid.UUID(studio_id))
                    if studio is not None:
                        from app.features.studios.branding import hides_slate

                        from_name, unbranded = studio.name, await hides_slate(db, studio)
            sender = get_email_sender()
            text = TEMPLATES.get(template, template).format(*params)
            subject_line = subject or "A message from your studio"
            if isinstance(sender, SignedEmailSender):
                await sender.send(
                    to=to, subject=subject_line, text=text, from_name=from_name, unbranded=unbranded
                )
            else:
                await sender.send(to=to, subject=subject_line, text=text, from_name=from_name)
        else:
            raise ValueError(f"unknown channel {channel}")
    except (AppError, ValueError) as exc:
        status, error = "failed", str(exc)[:300]
    async with session_factory()() as db:
        db.add(
            MessageLog(
                studio_id=uuid.UUID(studio_id) if studio_id else None,
                channel=channel,
                to_masked=_mask(to),
                template=template,
                status=status,
                error=error,
            )
        )
        await db.commit()
    if status == "failed":
        raise RuntimeError(error)  # the worker retries


def notify(
    db: AsyncSession,
    studio_id: uuid.UUID,
    kind: str,
    title: str,
    body: str | None = None,
    link: str | None = None,
) -> None:
    """Adds an in-app alert in the caller's transaction."""
    db.add(
        Notification(
            studio_id=studio_id,
            kind=kind,
            title=title[:160],
            body=(body or "")[:500] or None,
            link=link,
        )
    )


async def alert_once(
    db: AsyncSession,
    studio_id: uuid.UUID,
    kind: str,
    title: str,
    body: str | None = None,
    link: str | None = None,
    *,
    within: timedelta = timedelta(hours=20),
) -> bool:
    """Like notify(), but skips it when the same alert (kind and link) was raised recently, so a
    problem that repeats every hour shows once a day. Returns whether a new alert was added."""
    since = datetime.now(UTC) - within
    recent = await db.scalar(
        select(Notification.id)
        .where(
            Notification.studio_id == studio_id,
            Notification.kind == kind,
            Notification.link.is_(None) if link is None else Notification.link == link,
            Notification.created_at >= since,
        )
        .limit(1)
    )
    if recent is not None:
        return False
    notify(db, studio_id, kind, title, body, link)
    return True


# Who may see each alert: the capability needed to act on what it links to. Unknown kinds are
# owner/manager only, so a new alert never leaks to assigned-only staff by default.
KIND_CAPABILITY: dict[str, Capability] = {
    "task_due": Capability.CLIENTS_READ,
    "booking_details_missing": Capability.BOOKINGS_READ_ALL,
    "new_lead": Capability.CLIENTS_READ,
    "selection_submitted": Capability.MEDIA_MANAGE,
    "selector_added": Capability.MEDIA_MANAGE,
    "export_done": Capability.MEDIA_MANAGE,
    "drive_full": Capability.MEDIA_MANAGE,
    "drive_switched": Capability.MEDIA_MANAGE,
    "drive_error": Capability.MEDIA_MANAGE,
    "drive_paused": Capability.MEDIA_MANAGE,
    "drive_failed": Capability.MEDIA_MANAGE,
    "reminders_off": Capability.MEDIA_MANAGE,
    "family_review": Capability.STUDIO_MANAGE,
    "selected_cleanup": Capability.MEDIA_MANAGE,
    "drive_links_shared": Capability.MEDIA_MANAGE,
    "drive_copy_limit": Capability.MEDIA_MANAGE,
}

# Alerts the studio must act on (Google Drive storage, limits and shared links): shown first and
# as a banner above the page until read.
HIGH_PRIORITY = frozenset(
    {
        "export_done",
        "selected_cleanup",
        "drive_links_shared",
        "drive_copy_limit",
        "drive_full",
        "drive_failed",
        "drive_error",
    }
)


def _visible(ctx: StudioContext) -> ColumnElement[bool]:
    """Studio scope plus the kinds this member's role may see."""
    kinds = [kind for kind, cap in KIND_CAPABILITY.items() if ctx.can(cap)]
    scope = Notification.studio_id == ctx.studio_id
    if ctx.can(Capability.STUDIO_MANAGE):
        return and_(scope, or_(Notification.kind.in_(kinds), Notification.kind.not_in(list(KIND_CAPABILITY))))
    return and_(scope, Notification.kind.in_(kinds))


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    body: str | None
    link: str | None
    read: bool
    created_at: datetime
    priority: Literal["high", "normal"] = "normal"


class NotificationsOut(BaseModel):
    unread: int
    items: list[NotificationOut]


async def list_for_studio(db: AsyncSession, ctx: StudioContext) -> NotificationsOut:
    rows = await db.scalars(
        select(Notification).where(_visible(ctx)).order_by(Notification.created_at.desc()).limit(50)
    )
    unread = await db.scalar(
        select(func.count()).select_from(Notification).where(_visible(ctx), Notification.read_at.is_(None))
    )
    return NotificationsOut(
        unread=int(unread or 0),
        items=[
            NotificationOut(
                id=n.id,
                kind=n.kind,
                title=n.title,
                body=n.body,
                link=n.link,
                read=n.read_at is not None,
                created_at=n.created_at,
                priority="high" if n.kind in HIGH_PRIORITY else "normal",
            )
            for n in rows
        ],
    )


async def mark_read(db: AsyncSession, ctx: StudioContext, notification_id: uuid.UUID | None) -> None:
    query = update(Notification).where(_visible(ctx), Notification.read_at.is_(None))
    if notification_id:
        query = query.where(Notification.id == notification_id)
    result = await db.execute(query.values(read_at=func.now()))
    if notification_id and not getattr(result, "rowcount", 0):
        raise NotFoundError("Notification not found.")
    await db.commit()
