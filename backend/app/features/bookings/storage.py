"""Where a booking's originals are kept: the Google Drive folders the app made (inferred) and the
hard disk and folder the studio names by hand (or the desktop cull app reports)."""

import uuid
from typing import Annotated

from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import Order
from app.features.studios.dependencies import StudioContext

Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Path = Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)]


class DriveLocation(BaseModel):
    account: str | None  # the Google account's email
    path: str  # "<root>/<booking title>", as it shows in Drive
    url: str | None  # None until the first original reaches this account
    is_default: bool


class StorageOut(BaseModel):
    drives: list[DriveLocation]
    disk: str | None
    local_path: str | None


class StorageIn(BaseModel):
    disk: Line | None = None
    local_path: Path | None = None


async def _order(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, *, lock: bool = False) -> Order:
    query = select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id)
    order = await db.scalar(query.with_for_update() if lock else query)
    if order is None:
        raise NotFoundError("Booking not found.")
    return order


async def get_storage(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> StorageOut:
    from app.features.media.models import DriveConnection, DriveFolder

    ctx.require(Capability.BOOKINGS_READ_ALL)
    order = await _order(db, ctx, order_id)
    path = f"{get_settings().drive_root_folder_name}/{order.title}"
    rows = await db.execute(
        select(DriveConnection, DriveFolder.drive_folder_id)
        .join(DriveFolder, DriveFolder.connection_id == DriveConnection.id)
        .where(DriveFolder.studio_id == ctx.studio_id, DriveFolder.key == f"order:{order.id}")
        .order_by(DriveConnection.position)
    )
    drives = [
        DriveLocation(
            account=conn.google_email,
            path=path,
            url=f"https://drive.google.com/drive/folders/{folder_id}",
            is_default=conn.is_default,
        )
        for conn, folder_id in rows
    ]
    if not drives:
        # Nothing uploaded yet: where originals will go (the booking's chosen Drive, else the default).
        planned = None
        if order.drive_connection_id:
            planned = await db.scalar(
                select(DriveConnection).where(
                    DriveConnection.id == order.drive_connection_id,
                    DriveConnection.studio_id == ctx.studio_id,
                )
            )
        if planned is None:
            planned = await db.scalar(
                select(DriveConnection).where(
                    DriveConnection.studio_id == ctx.studio_id, DriveConnection.is_default.is_(True)
                )
            )
        if planned is not None:
            drives = [
                DriveLocation(
                    account=planned.google_email, path=path, url=None, is_default=planned.is_default
                )
            ]
    return StorageOut(drives=drives, disk=order.storage_disk, local_path=order.storage_local_path)


async def set_storage(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: StorageIn, *, source: str = "web"
) -> StorageOut:
    """From the booking page: sets what was sent. From the desktop cull app (`source="cull"`, which
    needs media rights instead): records the folder it culled, and the disk's volume name only while
    the studio hasn't named the disk itself."""
    ctx.require(Capability.MEDIA_MANAGE if source == "cull" else Capability.BOOKINGS_WRITE)
    order = await _order(db, ctx, order_id, lock=True)
    for field in data.model_fields_set:
        value = getattr(data, field) or None
        if field == "disk":
            if source != "cull" or not order.storage_disk:
                order.storage_disk = value
        else:
            order.storage_local_path = value
    audit.record(
        db,
        "booking.storage_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"disk": order.storage_disk, "local_path": order.storage_local_path, "source": source},
    )
    await db.commit()
    return await get_storage(db, ctx, order_id)
