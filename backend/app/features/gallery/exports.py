"""Job: put the album selection in the studio's Drive, sorted for the album designer.

    <Booking>/Selected/
        Important/<Function>/...      photos anyone marked Important
        Selected/<Function>/...       photos marked Selected (and not Important)
        With comments/<Function>/...  every photo someone commented on, plus Comments.txt

Drive copies the originals inside the studio's own account (no download through our servers), and
the studio downloads the whole folder from Drive. Re-running keeps Drive in step with the picks:
photos whose mark changed move, unmarked ones are removed, and Comments.txt is rewritten.

The copies take up the studio's Drive storage, so the Selected folders go to the Drive bin
`selected_copies_keep_days` after the last export (reminders 7 days and 1 day before), or as soon
as the studio says it has downloaded them. When Google's daily copy limit (750 GB per account) is
hit, the export stops, the studio is told, and it carries on the next day.
"""

import copy
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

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
REMIND_DAYS = (7, 1)  # reminders before the Selected copies go to the Drive bin
RETRY_AFTER = timedelta(hours=24)  # Google's daily limit is a rolling 24 hours


def delete_on(gallery: Gallery) -> datetime | None:
    """When the export's Selected copies go to the Drive bin (None: nothing there)."""
    state = gallery.export_state or {}
    if not state.get("roots") or not state.get("done_at"):
        return None
    done = datetime.fromisoformat(state["done_at"])
    return done + timedelta(days=get_settings().selected_copies_keep_days)


def export_size(gallery: Gallery) -> int:
    return int((gallery.export_state or {}).get("size", 0))


def _gb(size: int) -> str:
    return f"{size / 1024**3:.1f} GB"


def _when(value: datetime) -> str:
    return f"{value:%d %b %Y}"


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
        try:
            await _export(db, gallery)
        except google_drive.DriveQuotaError as exc:
            await db.rollback()
            gallery = await db.get_one(Gallery, uuid.UUID(gallery_id))
            state = copy.deepcopy(gallery.export_state or {})
            state["retry_after"] = (datetime.now(UTC) + RETRY_AFTER).isoformat()
            gallery.export_state = state
            await _quota_alert(db, gallery, full=isinstance(exc, google_drive.DriveStorageFullError))
            await db.commit()


async def _quota_alert(db: AsyncSession, gallery: Gallery, *, full: bool) -> None:
    from app.features.notifications.service import alert_once

    link = f"/bookings/{gallery.order_id}?tab=gallery&step=picks"
    if full:
        await alert_once(
            db,
            gallery.studio_id,
            "drive_full",
            f"Google Drive is full: {gallery.title}",
            "The album selection couldn't be copied because the studio's Google Drive is out of space. "
            "Free up space or add storage in Google; the export tries again tomorrow.",
            link,
        )
        return
    await alert_once(
        db,
        gallery.studio_id,
        "drive_copy_limit",
        f"Google Drive's daily limit was reached: {gallery.title}",
        "Google caps how much each Drive account can copy and upload a day (750 GB). The album "
        "selection export stopped part-way and carries on tomorrow; nothing needs doing.",
        link,
    )


async def _export(db: AsyncSession, gallery: Gallery) -> None:
    gallery_id = str(gallery.id)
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
    counts = {cat: 0 for cat in CATEGORIES}
    size = 0
    for item in picked.values():
        if item.photo.drive_file_id:
            for cat in item.categories():
                counts[cat] += 1
                size += item.photo.size_bytes
    state.pop("retry_after", None)
    state["reminded"] = []
    if roots:
        state["done_at"], state["size"] = datetime.now(UTC).isoformat(), size
    gallery.export_state = copy.deepcopy(state)
    from app.features.notifications.service import notify

    removal = delete_on(gallery)
    notify(
        db,
        gallery.studio_id,
        "export_done",
        f"Album selection is in Drive: {gallery.title}",
        f"{counts['important']} important, {counts['selected']} selected, "
        f"{counts['comments']} with comments. Open the Selected folder to download it. "
        + (
            f"These copies use about {_gb(size)} of your Google Drive and go to the Drive "
            f"bin on {_when(removal)}; download them before then."
            if removal
            else ""
        ),
        f"/bookings/{gallery.order_id}?tab=gallery&step=picks",
    )
    await db.commit()


async def _bin_roots(db: AsyncSession, gallery: Gallery) -> bool:
    """Sends every Selected root folder to the Drive bin; True when all are gone."""
    state = copy.deepcopy(gallery.export_state or {})
    roots: dict[str, str] = state.get("roots", {})
    order = await db.get_one(Order, gallery.order_id)
    default = await resolve_connection(db, gallery.studio_id, order, None)
    for acct, folder_id in list(roots.items()):
        found = default if acct == "default" else await connection_by_id(db, uuid.UUID(acct))
        if found is not None:
            try:
                async with google_drive.DriveClient(get_settings(), found[1]) as client:
                    await client.trash(folder_id)
            except google_drive.DriveTransientError:
                log.warning("export_cleanup_failed", gallery_id=str(gallery.id))
                continue
        # Disconnected account: Google already cut our access, so nothing left for us to bin.
        del roots[acct]
    if roots:
        gallery.export_state = state
        return False
    gallery.export_state = {
        "v": EXPORT_VERSION,
        "folders": {},
        "copies": {},
        "comments_file": {},
        "roots": {},
        "cleaned_at": datetime.now(UTC).isoformat(),
    }
    return True


async def cleanup_export(gallery_id: str) -> None:
    """Job: the studio has downloaded the selection; bin its Selected copies in Drive."""
    async with session_factory()() as db:
        gallery = await db.get(Gallery, uuid.UUID(gallery_id))
        if gallery is None:
            return
        await _bin_roots(db, gallery)
        await db.commit()


async def selected_copies_upkeep(now: datetime | None = None) -> dict[str, int]:
    """Hourly: reminds the studio 7 days and 1 day before the Selected copies go to the Drive bin,
    bins them when the day comes, and restarts exports that stopped at Google's daily limit."""
    from app.features.notifications.service import notify
    from app.jobs.queue import enqueue

    now = now or datetime.now(UTC)
    out = {"reminded": 0, "binned": 0, "resumed": 0}
    async with session_factory()() as db:
        galleries = list(
            await db.scalars(
                select(Gallery).where(
                    Gallery.export_state["roots"].astext != "{}",
                    Gallery.export_state.has_key("roots"),
                )
            )
        )
        for gallery in galleries:
            state = gallery.export_state or {}
            if (retry := state.get("retry_after")) and datetime.fromisoformat(retry) <= now:
                await enqueue(
                    "selection.export_to_drive", lock=f"export:{gallery.id}", gallery_id=str(gallery.id)
                )
                out["resumed"] += 1
                continue
            removal = delete_on(gallery)
            if removal is None or state.get("retry_after"):
                continue
            if removal <= now:
                if await _bin_roots(db, gallery):
                    out["binned"] += 1
                continue
            reminded = list(state.get("reminded", []))
            due = [d for d in REMIND_DAYS if removal - now <= timedelta(days=d) and d not in reminded]
            if due:
                days = min(due)  # only the most urgent one when several are due at once
                reminded += due
                notify(
                    db,
                    gallery.studio_id,
                    "selected_cleanup",
                    f"Selected copies leave your Drive {'tomorrow' if days == 1 else 'in a week'}: "
                    f"{gallery.title}",
                    f"The album selection's copies in your Google Drive (about {_gb(export_size(gallery))}) "
                    f"go to the Drive bin on {_when(removal)} to free your storage. Download the "
                    "Selected folder before then; the originals in the function folders stay.",
                    f"/bookings/{gallery.order_id}?tab=gallery&step=picks",
                )
                out["reminded"] += 1
                gallery.export_state = {**state, "reminded": reminded}
        await db.commit()
    return out
