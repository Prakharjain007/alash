"""In-app reminders for booking details a studio has chosen to track."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.database.session import session_factory
from app.features.bookings.models import EventFunction, Order, OrderStatus
from app.features.bookings.service import missing_details
from app.features.notifications.service import notify
from app.features.studios.models import Studio
from app.features.studios.schemas import BookingReminderSettings


def reminder_messages(
    order: Order, settings: BookingReminderSettings, *, today: date, solo_mode: bool
) -> list[str]:
    last = order.booking_details_reminded_on
    if not settings.details or (last is not None and last >= today):
        return []

    upcoming = [event for event in order.functions if event.event_date is None or event.event_date >= today]
    if not upcoming:
        return []

    weekly_due = settings.weekly and (last is None or today - last >= timedelta(days=7))
    if not weekly_due:
        if not settings.daily_before_event:
            return []
        upcoming = [
            event
            for event in upcoming
            if event.event_date is not None and 1 <= (event.event_date - today).days <= 7
        ]
        if not upcoming:
            return []

    return [
        detail.message
        for detail in missing_details(order, solo_mode=solo_mode, functions=upcoming)
        if detail.key in settings.details
    ]


async def booking_detail_reminders(now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    count = 0
    async with session_factory()() as db:
        studio_ids = list(
            await db.scalars(
                select(Studio.id).where(Studio.suspended_at.is_(None), Studio.booking_reminders != {})
            )
        )
        for studio_id in studio_ids:
            studio = await db.scalar(
                select(Studio)
                .where(Studio.id == studio_id, Studio.suspended_at.is_(None))
                .with_for_update(skip_locked=True)
            )
            if studio is None:
                continue
            settings = BookingReminderSettings.model_validate(studio.booking_reminders)
            local = now.astimezone(ZoneInfo(studio.timezone))
            if not (settings.weekly or settings.daily_before_event) or not settings.details or local.hour < 9:
                await db.commit()
                continue
            today = local.date()
            orders = await db.scalars(
                select(Order)
                .where(
                    Order.studio_id == studio_id,
                    Order.status.in_([OrderStatus.QUOTED, OrderStatus.CONFIRMED]),
                    or_(
                        Order.booking_details_reminded_on.is_(None),
                        Order.booking_details_reminded_on < today,
                    ),
                )
                .options(
                    selectinload(Order.functions).selectinload(EventFunction.crew_links),
                    selectinload(Order.functions).selectinload(EventFunction.staff_links),
                    selectinload(Order.contacts),
                )
            )
            for order in orders:
                messages = reminder_messages(order, settings, today=today, solo_mode=studio.solo_mode)
                if not messages:
                    continue
                notify(
                    db,
                    studio_id,
                    "booking_details_missing",
                    f"Missing booking details: {order.title}",
                    " · ".join(messages),
                    f"/bookings/{order.id}",
                )
                order.booking_details_reminded_on = today
                count += 1
            await db.commit()
    return count
