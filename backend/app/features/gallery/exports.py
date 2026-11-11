"""Job: put the album selection in the studio's Drive, sorted for the album designer.

    <Booking>/Selected/
        Important/<Function>/...      photos anyone marked Important
        Selected/<Function>/...       photos marked Selected (and not Important)
        With comments/<Function>/...  every photo someone commented on, plus Comments.txt

Drive copies the originals inside the studio's own account (no download through our servers), and
the studio downloads the whole folder from Drive. Re-running keeps Drive in step with the picks:
photos whose mark changed move, unmarked ones are removed, and Comments.txt is rewritten.
"""

import copy
import uuid
from collections import defaultdict
from dataclasses import dataclass, field

import structlog
from sqlalchemy import or_, select

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.bookings.models import Order
from app.features.gallery.models import Gallery, Mark, Pick, Selector
from app.features.media.drive import connection_by_id, ensure_folder, resolve_connection
from app.features.media.models import Folder, Photo
from app.integrations import google_drive

log = structlog.get_logger(__name__)

EXPORT_VERSION = 2
CATEGORIES = {"important": "Important", "selected": "Selected", "comments": "With comments"}
MARK_LABEL = {Mark.SELECTED: "Selected", Mark.IMPORTANT: "Important", Mark.REMOVED: "Remove"}


@dataclass
class _Picked:
    photo: Photo
    folder: str
    marks: set[Mark] = field(default_factory=set)
    comments: list[tuple[str, Mark | None, str]] = field(default_factory=list)  # who, mark, comment

    def categories(self) -> list[str]:
        out = []
        if Mark.IMPORTANT in self.marks:
            out.append("important")
        elif Mark.SELECTED in self.marks:
            out.append("selected")
        if self.comments:
            out.append("comments")
        return out


async def picked_photos(db: object, gallery_id: uuid.UUID) -> dict[uuid.UUID, _Picked]:
    """Photos that are selected, important or commented on, with every selector's mark and comment."""
    rows = await db.execute(  # type: ignore[attr-defined]
        select(Photo, Folder.name, Pick.mark, Pick.comment, Selector.name)
        .join(Folder, Folder.id == Photo.folder_id)
        .join(Pick, Pick.photo_id == Photo.id)
        .join(Selector, Selector.id == Pick.selector_id)
        .where(
            Selector.gallery_id == gallery_id,
            or_(Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT]), Pick.comment.is_not(None)),
        )
        .order_by(Folder.position, Photo.original_filename)
    )
    out: dict[uuid.UUID, _Picked] = {}
    for photo, folder_name, mark, comment, who in rows:
        item = out.setdefault(photo.id, _Picked(photo, folder_name))
        if mark in (Mark.SELECTED, Mark.IMPORTANT):
            item.marks.add(mark)
        if comment and comment.strip():
            item.comments.append((who, mark, comment.strip()))
    return out


def comments_text(title: str, items: list[_Picked]) -> bytes:
    """Comments.txt: each commented photo, where it is, and what each person said."""
    lines = [f"Comments on the album selection: {title}", ""]
    for item in items:
        lines.append(f"{item.folder} / {item.photo.original_filename}")
        for who, mark, comment in item.comments:
            label = f" ({MARK_LABEL[mark]})" if mark else ""
            lines.append(f"    {who}{label}: {comment}")
        lines.append("")
    return "\r\n".join(lines).encode("utf-8")


async def export_selection(gallery_id: str) -> None:
    async with session_factory()() as db:
        gallery = await db.get(Gallery, uuid.UUID(gallery_id))
        if gallery is None:
            return
        order = await db.get_one(Order, gallery.order_id)
        picked = await picked_photos(db, gallery.id)
        state = copy.deepcopy(gallery.export_state or {})
        if state.get("v") != EXPORT_VERSION:  # earlier exports used one flat Selected folder
            state = {"v": EXPORT_VERSION, "folders": {}, "copies": {}, "comments_file": {}, "roots": {}}
        folders: dict[str, str] = state["folders"]
        copies: dict[str, str] = state["copies"]  # "<account>:<category>:<photo>" -> Drive file id
        comment_files: dict[str, str] = state["comments_file"]
        roots: dict[str, str] = state["roots"]

        # What should exist, per Google account (Drive copies only within one account).
        wanted: dict[uuid.UUID | None, list[tuple[str, _Picked]]] = defaultdict(list)
        for item in picked.values():
            if item.photo.drive_file_id:
                for cat in item.categories():
                    wanted[item.photo.drive_connection_id].append((cat, item))
        accounts = set(wanted) | {
            None if k.split(":", 1)[0] == "default" else uuid.UUID(k.split(":", 1)[0]) for k in copies
        }
        default = await resolve_connection(db, gallery.studio_id, order, None)
        for account_id in accounts:
            found = await connection_by_id(db, account_id) if account_id else default
            if found is None:
                continue
            conn, token = found
            acct = str(account_id) if account_id else "default"
            items = wanted.get(account_id, [])
            keep = {f"{acct}:{cat}:{item.photo.id}" for cat, item in items}
            async with google_drive.DriveClient(get_settings(), token) as client:
                # Remove copies that no longer match the picks (unmarked, or moved category).
                for stale in [k for k in copies if k.startswith(f"{acct}:") and k not in keep]:
                    try:
                        await client.trash(copies[stale])
                    except google_drive.DriveTransientError:
                        log.warning("export_trash_failed", gallery_id=gallery_id)
                        continue
                    del copies[stale]
                if not items:
                    continue
                if acct not in roots:
                    order_folder = await ensure_folder(db, client, conn, order, None)
                    roots[acct] = await client.create_folder("Selected", order_folder)

                async def folder_for(cat: str, function: str | None, acct: str = acct) -> str:
                    key = f"{acct}:{cat}:{function or ''}"
                    if key not in folders:
                        parent = roots[acct] if function is None else await folder_for(cat, None)
                        folders[key] = await client.create_folder(function or CATEGORIES[cat], parent)
                    return folders[key]

                for cat, item in items:
                    key = f"{acct}:{cat}:{item.photo.id}"
                    if key in copies:
                        continue
                    assert item.photo.drive_file_id
                    copies[key] = await client.copy(
                        item.photo.drive_file_id,
                        parent=await folder_for(cat, item.folder),
                        name=item.photo.original_filename,
                    )
                    gallery.export_state = copy.deepcopy(state)
                    await db.commit()
                commented = [item for cat, item in items if cat == "comments"]
                if acct in comment_files:
                    try:
                        await client.trash(comment_files.pop(acct))
                    except google_drive.DriveTransientError:
                        log.warning("export_trash_failed", gallery_id=gallery_id)
                if commented:
                    comment_files[acct] = await client.upload(
                        name="Comments.txt",
                        parent=await folder_for("comments", None),
                        content_type="text/plain",
                        data=comments_text(gallery.title, commented),
                    )
        gallery.export_state = copy.deepcopy(state)
        counts = {cat: 0 for cat in CATEGORIES}
        for item in picked.values():
            if item.photo.drive_file_id:
                for cat in item.categories():
                    counts[cat] += 1
        from app.features.notifications.service import notify

        notify(
            db,
            gallery.studio_id,
            "export_done",
            f"Album selection is in Drive: {gallery.title}",
            f"{counts['important']} important, {counts['selected']} selected, "
            f"{counts['comments']} with comments. Open the Selected folder to download it.",
            f"/bookings/{gallery.order_id}?tab=gallery&step=picks",
        )
        await db.commit()
