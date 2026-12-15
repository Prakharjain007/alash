"""Culled photos sent from Slate Cull, and adding them to a booking's album selection.

The desktop app uploads into private ("Slate Cull · <function>") folders so nothing reaches the couple
half-finished. The booking's Album selection tab shows what arrived and adds the finished folders to
the gallery in one step, so the studio goes from culled picks to sending the selection link.
"""

import uuid

from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.media import service
from app.features.media.models import Folder, Photo, PhotoStatus
from app.features.studios.dependencies import StudioContext

CULL_PREFIX = "Slate Cull · "


def cull_folder_name(name: str) -> str:
    return (CULL_PREFIX + name)[:120].rstrip()


class CullFolderState(BaseModel):
    id: uuid.UUID
    name: str
    hidden: bool
    photos: int
    ready: int
    processing: int
    failed: int


class CullHandoff(BaseModel):
    folders: list[CullFolderState]
    waiting: int
    """Finished photos in private folders: what "Add to album selection" would show to the couple."""
    processing: int
    added: int
    """Photos already visible in album selection from Slate Cull folders."""


async def handoff(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> CullHandoff:
    ctx.require(Capability.MEDIA_MANAGE)
    await service.order_for_media(db, ctx, order_id, write=False)
    original = Photo.is_raw.is_(False)
    rows = await db.execute(
        select(
            Folder.id,
            Folder.name,
            Folder.hidden,
            func.count(Photo.id).filter(original),
            func.count(Photo.id).filter(original, Photo.status == PhotoStatus.READY),
            func.count(Photo.id).filter(original, Photo.status == PhotoStatus.FAILED),
        )
        .outerjoin(Photo, Photo.folder_id == Folder.id)
        .where(
            Folder.order_id == order_id,
            Folder.studio_id == ctx.studio_id,
            Folder.name.startswith(CULL_PREFIX, autoescape=True),
        )
        .group_by(Folder.id)
        .order_by(case((Folder.hidden, 0), else_=1), Folder.created_at, Folder.id)
    )
    folders = [
        CullFolderState(
            id=fid,
            name=name.removeprefix(CULL_PREFIX),
            hidden=hidden,
            photos=photos,
            ready=ready,
            failed=failed,
            processing=photos - ready - failed,
        )
        for fid, name, hidden, photos, ready, failed in rows
    ]
    private = [f for f in folders if f.hidden]
    return CullHandoff(
        folders=folders,
        waiting=sum(f.ready for f in private),
        processing=sum(f.processing for f in private),
        added=sum(f.ready for f in folders if not f.hidden),
    )


async def publish(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> CullHandoff:
    """Shows every finished private Slate Cull folder in the booking's gallery.

    A folder still processing stays private so the couple never sees half a function; the tab
    offers the button again once it finishes."""
    state = await handoff(db, ctx, order_id)
    ready = {f.id: f.ready for f in state.folders if f.hidden and f.ready and not f.processing}
    if ready:
        folders = (
            await db.scalars(
                select(Folder)
                .where(Folder.id.in_(ready), Folder.studio_id == ctx.studio_id, Folder.hidden.is_(True))
                .with_for_update()
            )
        ).all()
        for folder in folders:
            folder.hidden = False
        audit.record(
            db,
            "cull.folders_published",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type="order",
            entity_id=order_id,
            data={"folders": len(folders), "photos": sum(ready[f.id] for f in folders)},
        )
        await db.commit()
    return await handoff(db, ctx, order_id)
