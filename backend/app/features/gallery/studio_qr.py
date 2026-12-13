"""The studio's one QR code: a single printed code that lists the studio's live events.

A guest scans it, picks their event, and continues to that event's guest page (consent first,
search inside that one event only: hard rule, never across events). Only galleries the studio
opted in (`on_studio_qr`), that are published, have face search on and haven't expired are
listed, so a couple's event never appears on it without the studio choosing so. The page never
lists events to whoever holds the code: the guest types part of the couple's name (3+ letters) and
sees only events whose title has a word starting with it, so couples' names aren't on show.

Service only; the HTTP routes are in `studio_qr_router.py`.
"""

import io
import secrets
import uuid
from datetime import UTC, date, datetime

import segno
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import EventFunction
from app.features.gallery.models import Gallery
from app.features.studios.branding import hides_slate
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.storage import get_storage

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I: read off a printed card
CODE_LENGTH = 8


class StudioQrOut(BaseModel):
    code: str
    url: str
    events_listed: int


class QrEvent(BaseModel):
    title: str
    guest_code: str
    first_date: date | None


class StudioQrPage(BaseModel):
    studio_name: str
    studio_logo_url: str | None
    brand_color: str | None
    white_label: bool = Field(default=False, description="The studio hides Studio Slate on client pages")
    events: list[QrEvent]


def _url(code: str) -> str:
    return f"{get_settings().frontend_url}/s/{code}"


async def _ensure_code(db: AsyncSession, ctx: StudioContext) -> str:
    """The studio's code, made on first use. The studio row is locked while it is made, so two
    first requests at once can't each write a different code (one would then be dead in print)."""
    ctx.require(Capability.MEDIA_MANAGE)
    if ctx.studio.qr_code:
        return ctx.studio.qr_code
    studio = await db.scalar(
        select(Studio)
        .where(Studio.id == ctx.studio_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert studio is not None
    if not studio.qr_code:
        while True:
            code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
            if not await db.scalar(select(Studio.id).where(Studio.qr_code == code)):
                break
        studio.qr_code = code
        audit.record(
            db,
            "studio.qr_created",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type="studio",
            entity_id=ctx.studio_id,
        )
    await db.commit()
    assert studio.qr_code
    return studio.qr_code


def _live(studio_id: uuid.UUID) -> list[ColumnElement[bool]]:
    return [
        Gallery.studio_id == studio_id,
        Gallery.on_studio_qr.is_(True),
        Gallery.published.is_(True),
        Gallery.ai_enabled.is_(True),
        Gallery.expires_at > datetime.now(UTC),
    ]


async def studio_qr(db: AsyncSession, ctx: StudioContext) -> StudioQrOut:
    code = await _ensure_code(db, ctx)
    listed = await db.scalar(select(func.count()).select_from(Gallery).where(*_live(ctx.studio_id)))
    return StudioQrOut(code=code, url=_url(code), events_listed=int(listed or 0))


async def studio_qr_svg(db: AsyncSession, ctx: StudioContext) -> bytes:
    buffer = io.BytesIO()
    segno.make(_url(await _ensure_code(db, ctx)), error="m").save(
        buffer, kind="svg", scale=8, border=2, dark="#292421"
    )
    return buffer.getvalue()


MIN_QUERY = 3


def _like_word_start(q: str) -> str:
    """Escapes LIKE wildcards so the guest's text matches literally (escape character: backslash)."""
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def public_page(db: AsyncSession, code: str, q: str | None = None) -> StudioQrPage:
    """Public: the studio's name and, for a search of 3+ letters, its matching live events."""
    await rate_limit.guard_lookups("studio-qr")
    studio = await db.scalar(select(Studio).where(Studio.qr_code == code.upper()))
    if studio is None or studio.suspended_at is not None:
        await rate_limit.count_miss("studio-qr")
        raise NotFoundError("This studio code isn't valid.", code="studio_qr_not_found")
    first = (
        select(func.min(EventFunction.event_date))
        .where(EventFunction.order_id == Gallery.order_id)
        .correlate(Gallery)
        .scalar_subquery()
    )
    term = (q or "").strip()
    rows: list[tuple[str, str, date | None]] = []
    if len(term) >= MIN_QUERY:
        safe = _like_word_start(term)
        rows = [
            (t, c, d)
            for t, c, d in await db.execute(
                select(Gallery.title, Gallery.guest_code, first.label("first"))
                .where(
                    *_live(studio.id),
                    Gallery.title.ilike(f"{safe}%", escape="\\")
                    | Gallery.title.ilike(f"% {safe}%", escape="\\"),
                )
                .order_by(first.desc().nulls_last(), Gallery.created_at.desc())
                .limit(5)
            )
        ]
    logo = get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None
    return StudioQrPage(
        studio_name=studio.name,
        white_label=await hides_slate(db, studio),
        studio_logo_url=logo,
        brand_color=studio.brand_color,
        events=[QrEvent(title=t, guest_code=c, first_date=d) for t, c, d in rows],
    )
