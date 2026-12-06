""" "Next step" for every open booking, for the Today view: what the studio should do next to move
the wedding from query to paid, and which of those are late. Studio Slate does the chasing."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Capability
from app.features.billing import service as billing
from app.features.billing.models import Quotation, QuotationVersion
from app.features.bookings import schemas
from app.features.bookings.models import EventFunction, Order, OrderStatus
from app.features.clients.models import Client
from app.features.gallery.models import Gallery, Selector
from app.features.media.models import Photo, PhotoStatus
from app.features.studios.dependencies import StudioContext

# How long each step may wait before it counts as late.
FOLLOW_UP_AFTER = timedelta(days=3)  # a quotation sent without an answer
UPLOAD_WITHIN = timedelta(days=14)  # after the last function
SELECTION_WITHIN = timedelta(days=21)  # after the gallery is shared
LIMIT = 30


def _now() -> datetime:
    return datetime.now(UTC)


async def next_steps(db: AsyncSession, ctx: StudioContext) -> list[schemas.NextStep]:
    """One step per open booking, late ones first. Money steps only for people who see money."""
    ctx.require(Capability.BOOKINGS_READ_ALL)
    finance = ctx.can(Capability.FINANCE_READ)
    today = _now().date()
    now = _now()

    orders = list(
        (
            await db.execute(
                select(Order, Client.full_name)
                .join(Client, Client.id == Order.client_id)
                .where(
                    Order.studio_id == ctx.studio_id,
                    Order.status.in_([OrderStatus.QUOTED, OrderStatus.CONFIRMED]),
                )
            )
        ).all()
    )
    if not orders:
        return []
    ids = [o.id for o, _ in orders]

    dates: dict[uuid.UUID, tuple[date | None, date | None]] = {
        oid: (first, last)
        for oid, first, last in await db.execute(
            select(
                EventFunction.order_id, func.min(EventFunction.event_date), func.max(EventFunction.event_date)
            )
            .where(EventFunction.order_id.in_(ids))
            .group_by(EventFunction.order_id)
        )
    }
    latest_version = (
        select(QuotationVersion.quotation_id, func.max(QuotationVersion.version).label("v"))
        .group_by(QuotationVersion.quotation_id)
        .subquery()
    )
    quotes: dict[uuid.UUID, tuple[datetime | None, bool]] = {}
    for oid, sent_at, accepted in await db.execute(
        select(
            Quotation.order_id,
            QuotationVersion.sent_at,
            (Quotation.client_accepted_version.is_not(None)) | (Quotation.accepted_version.is_not(None)),
        )
        .join(latest_version, latest_version.c.quotation_id == Quotation.id)
        .join(
            QuotationVersion,
            (QuotationVersion.quotation_id == Quotation.id)
            & (QuotationVersion.version == latest_version.c.v),
        )
        .where(Quotation.order_id.in_(ids))
    ):
        if oid is not None:
            quotes[oid] = (sent_at, bool(accepted))
    photos: dict[uuid.UUID, int] = {
        oid: int(n)
        for oid, n in await db.execute(
            select(Photo.order_id, func.count())
            .where(Photo.order_id.in_(ids), Photo.status == PhotoStatus.READY)
            .group_by(Photo.order_id)
        )
        if oid is not None
    }
    galleries = {g.order_id: g for g in await db.scalars(select(Gallery).where(Gallery.order_id.in_(ids)))}
    couple: dict[uuid.UUID, Selector] = {
        s.gallery_id: s
        for s in await db.scalars(
            select(Selector).where(
                Selector.gallery_id.in_([g.id for g in galleries.values()]), Selector.is_primary.is_(True)
            )
        )
    }
    paid = await billing.paid_for_orders(db, ids) if finance else {}

    steps: list[schemas.NextStep] = []
    for order, client_name in orders:
        first, last = dates.get(order.id, (None, None))

        def step(
            key: str,
            label: str,
            tab: str,
            late: bool = False,
            since: date | None = None,
            order: Order = order,
            client_name: str = client_name,
            first: date | None = first,
        ) -> None:
            steps.append(
                schemas.NextStep.model_validate(
                    {
                        "order_id": order.id,
                        "title": order.title,
                        "client_name": client_name,
                        "key": key,
                        "label": label,
                        "tab": tab,
                        "late": late,
                        "since": since,
                        "first_date": first,
                    }
                )
            )

        if order.status == OrderStatus.QUOTED:
            sent_at, accepted = quotes.get(order.id, (None, False))
            if sent_at is None:
                step("send_quotation", "Send the quotation", "quotation")
            elif accepted:
                step("mark_booked", "Accepted: mark as booked", "functions")
            else:
                waiting = now - sent_at
                step(
                    "follow_up",
                    "Follow up on the quotation",
                    "quotation",
                    late=waiting > FOLLOW_UP_AFTER,
                    since=sent_at.date(),
                )
            continue

        balance = order.total_amount_paise - paid.get(order.id, 0)
        if (
            finance
            and order.total_amount_paise > 0
            and paid.get(order.id, 0) == 0
            and (first or today) >= today
        ):
            step("record_advance", "Record the advance", "money")
            continue
        if last is None or last >= today:
            continue  # nothing to chase before the wedding beyond the advance
        gallery = galleries.get(order.id)
        if photos.get(order.id, 0) == 0:
            step("upload", "Upload the photos", "photos", late=today - last > UPLOAD_WITHIN, since=last)
            continue
        if gallery is None or not gallery.published:
            step("share_gallery", "Share the gallery", "gallery", since=last)
            continue
        selector = couple.get(gallery.id)
        if gallery.selection_enabled and selector is not None and selector.submitted_at is None:
            shared = gallery.updated_at.date() if gallery.updated_at else last
            step(
                "selection",
                "Waiting for the couple's picks",
                "gallery",
                late=today - shared > SELECTION_WITHIN,
                since=shared,
            )
            continue
        if (
            selector is not None
            and selector.submitted_at is not None
            and not (gallery.export_state or {}).get("copies")
        ):
            step("export", "Export the picks to Drive", "gallery", since=selector.submitted_at.date())
            continue
        if finance and balance > 0:
            step("collect", "Collect the balance", "money", late=True, since=last)

    steps.sort(key=lambda s: (not s.late, s.since or s.first_date or date.max))
    return steps[:LIMIT]
