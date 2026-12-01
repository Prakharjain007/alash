"""Films in a gallery: the studio uploads the wedding film, teaser or reels; the family watches
(and, when downloads are on, saves) them from the gallery. Files live in R2 like web copies;
playback uses short-lived signed links, never the API."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import Request
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import BigInteger, ForeignKey, String, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.database.base import Base, UUIDPrimaryKey
from app.features.audit import service as audit
from app.features.gallery import service as galleries
from app.features.studios.dependencies import StudioContext
from app.integrations.storage import get_storage

VIDEO_MAX_BYTES = 4 * 1024**3  # one browser upload; longer films go as a link
MAX_VIDEOS = 20
PLAY_TTL = 6 * 3600
VideoType = Literal["video/mp4", "video/quicktime", "video/webm"]
_EXT = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}


class GalleryVideo(UUIDPrimaryKey, Base):
    __tablename__ = "gallery_videos"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    key: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(40))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    position: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class VideoUploadIn(BaseModel):
    content_type: VideoType
    size_bytes: Annotated[int, Field(gt=0, le=VIDEO_MAX_BYTES)]


class VideoTicket(BaseModel):
    key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class VideoIn(BaseModel):
    key: Annotated[str, StringConstraints(max_length=300)]
    title: Title


class VideoOut(BaseModel):
    id: uuid.UUID
    title: str
    size_bytes: int
    content_type: str
    url: str = Field(description="Signed link for playing it, valid for a few hours")
    download_url: str | None = None


def _prefix(studio_id: uuid.UUID, order_id: uuid.UUID) -> str:
    return f"studios/{studio_id}/orders/{order_id}/videos/"


def _out(v: GalleryVideo, downloads: bool) -> VideoOut:
    storage = get_storage()
    return VideoOut(
        id=v.id,
        title=v.title,
        size_bytes=v.size_bytes,
        content_type=v.content_type,
        url=storage.presign_download(v.key, PLAY_TTL),
        download_url=(
            storage.presign_download(v.key, PLAY_TTL, filename=f"{v.title}.{_EXT.get(v.content_type, 'mp4')}")
            if downloads
            else None
        ),
    )


async def _list(db: AsyncSession, order_id: uuid.UUID) -> list[GalleryVideo]:
    return list(
        await db.scalars(
            select(GalleryVideo)
            .where(GalleryVideo.order_id == order_id)
            .order_by(GalleryVideo.position, GalleryVideo.created_at)
        )
    )


async def list_videos(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> list[VideoOut]:
    gallery = await galleries.get_or_create(db, ctx, order_id)
    await db.commit()
    return [_out(v, True) for v in await _list(db, gallery.order_id)]


async def upload_ticket(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: VideoUploadIn
) -> VideoTicket:
    ctx.require(Capability.MEDIA_MANAGE)
    gallery = await galleries.get_or_create(db, ctx, order_id)
    await db.commit()
    key = f"{_prefix(ctx.studio_id, gallery.order_id)}{uuid.uuid4().hex}.{_EXT[data.content_type]}"
    signed = get_storage().presign_upload(key, data.content_type, VIDEO_MAX_BYTES)
    return VideoTicket(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def add_video(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: VideoIn
) -> list[VideoOut]:
    ctx.require(Capability.MEDIA_MANAGE)
    gallery = await galleries.get_or_create(db, ctx, order_id)
    prefix = _prefix(ctx.studio_id, gallery.order_id)
    if not data.key.startswith(prefix) or "/" in data.key[len(prefix) :]:
        raise UnprocessableError("That film wasn't uploaded here.", code="invalid_upload")
    existing = await _list(db, gallery.order_id)
    if len(existing) >= MAX_VIDEOS:
        raise ConflictError(f"A gallery holds up to {MAX_VIDEOS} films.", code="too_many_videos")
    if any(v.key == data.key for v in existing):
        raise ConflictError("This film is already in the gallery.", code="video_exists")
    info = await get_storage().head(data.key)
    if info is None:
        raise UnprocessableError("The film didn't finish uploading. Try again.", code="invalid_upload")
    ext = data.key.rsplit(".", 1)[-1]
    content_type = next((t for t, e in _EXT.items() if e == ext), "video/mp4")
    db.add(
        GalleryVideo(
            studio_id=ctx.studio_id,
            order_id=gallery.order_id,
            title=data.title,
            key=data.key,
            content_type=content_type,
            size_bytes=info.size,
            position=len(existing),
        )
    )
    audit.record(
        db,
        "gallery.video_added",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=gallery.order_id,
    )
    await db.commit()
    return [_out(v, True) for v in await _list(db, gallery.order_id)]


async def remove_video(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, video_id: uuid.UUID
) -> list[VideoOut]:
    ctx.require(Capability.MEDIA_MANAGE)
    gallery = await galleries.get_or_create(db, ctx, order_id)
    video = await db.scalar(
        select(GalleryVideo).where(GalleryVideo.id == video_id, GalleryVideo.order_id == gallery.order_id)
    )
    if video is None:
        raise NotFoundError("Film not found.")
    key = video.key
    await db.delete(video)
    await db.commit()
    await get_storage().delete(key)
    return [_out(v, True) for v in await _list(db, gallery.order_id)]


async def public_videos(db: AsyncSession, code: str, request: Request) -> list[VideoOut]:
    """Films for anyone who opened the gallery (couple, family or a view-only link); guests on the
    selfie page don't get them."""
    from app.features.gallery import public

    access = await public.load(db, code, request)
    public._require_access(access)
    if access.kind == "guest":
        return []
    return [_out(v, access.gallery.client_downloads) for v in await _list(db, access.gallery.order_id)]
