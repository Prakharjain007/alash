"""Job: copy every selected or important original into <booking>/Selected/<folder> in Drive."""

import uuid

import structlog
from sqlalchemy import select

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.bookings.models import Order
from app.features.gallery.models import Gallery, Mark, Pick, Selector
from app.features.media.drive import connection_by_id, ensure_folder, resolve_connection
from app.features.media.models import Folder, Photo
from app.integrations import google_drive

log = structlog.get_logger(__name__)


async def export_selection(gallery_id: str) -> None:
    """Copies selected and important originals into "Selected/<Function>" in Drive. A booking can
    have originals in several Google accounts and Drive copies only within one account, so each
    account gets its own Selected folder with the photos it holds."""
    async with session_factory()() as db:
        gallery = await db.get(Gallery, uuid.UUID(gallery_id))
        if gallery is None:
            return
        order = await db.get_one(Order, gallery.order_id)
        rows = (
            await db.execute(
                select(Photo, Folder.name)
                .join(Folder, Folder.id == Photo.folder_id)
                .join(Pick, Pick.photo_id == Photo.id)
                .join(Selector, Selector.id == Pick.selector_id)
                .where(
                    Selector.gallery_id == gallery.id,
                    Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT]),
                    Photo.drive_file_id.is_not(None),
                )
                .distinct()
            )
        ).all()
        state = dict(gallery.export_state or {})
        copies: dict[str, str] = dict(state.get("copies", {}))
        folders: dict[str, str] = dict(state.get("folders", {}))
        default = await resolve_connection(db, gallery.studio_id, order, None)
        by_account: dict[uuid.UUID | None, list[tuple[Photo, str]]] = {}
        for photo, folder_name in rows:
            if str(photo.id) not in copies:
                by_account.setdefault(photo.drive_connection_id, []).append((photo, folder_name))
        for account_id, items in by_account.items():
            found = await connection_by_id(db, account_id) if account_id else default
            if found is None:
                continue
            conn, token = found
            prefix = f"{conn.id}:"
            async with google_drive.DriveClient(get_settings(), token) as client:
                order_folder = await ensure_folder(db, client, conn, order, None)
                if prefix + "selected_root" not in folders:
                    folders[prefix + "selected_root"] = await client.create_folder("Selected", order_folder)
                for photo, folder_name in items:
                    key = prefix + folder_name
                    if key not in folders:
                        folders[key] = await client.create_folder(
                            folder_name, folders[prefix + "selected_root"]
                        )
                    assert photo.drive_file_id
                    copies[str(photo.id)] = await client.copy(
                        photo.drive_file_id, parent=folders[key], name=photo.original_filename
                    )
                    gallery.export_state = {"folders": folders, "copies": copies}
                    await db.commit()
        gallery.export_state = {"folders": folders, "copies": copies}
        from app.features.notifications.service import notify

        notify(
            db,
            gallery.studio_id,
            "export_done",
            f"Selected photos copied to Drive: {gallery.title}",
            f"{len(copies)} originals are in the Selected folder.",
            f"/bookings/{gallery.order_id}",
        )
        await db.commit()
