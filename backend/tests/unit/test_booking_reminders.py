from datetime import date, timedelta
from uuid import uuid4

from app.features.bookings.models import EventFunction, Order, OrderStatus
from app.features.bookings.reminders import reminder_messages
from app.features.studios.schemas import BookingReminderSettings

TODAY = date(2026, 12, 6)


def test_daily_reminder_is_limited_to_the_upcoming_week_and_stops_after_completion() -> None:
    event = EventFunction(id=uuid4(), name="Ceremony", event_date=TODAY + timedelta(days=7), venue=None)
    order = Order(status=OrderStatus.CONFIRMED, functions=[event], contacts=[])
    settings = BookingReminderSettings(daily_before_event=True, details=["no_venue"])
    assert reminder_messages(order, settings, today=TODAY, solo_mode=False) == ["No venue for Ceremony"]

    order.booking_details_reminded_on = TODAY
    assert reminder_messages(order, settings, today=TODAY, solo_mode=False) == []
    event.venue = "Rose Hall"
    assert reminder_messages(order, settings, today=TODAY + timedelta(days=1), solo_mode=False) == []


def test_weekly_reminder_checks_only_selected_details_and_skips_past_bookings() -> None:
    event = EventFunction(id=uuid4(), name="Ceremony", event_date=None, venue=None)
    order = Order(status=OrderStatus.QUOTED, functions=[event], contacts=[])
    settings = BookingReminderSettings(weekly=True, details=["no_date"])
    assert reminder_messages(order, settings, today=TODAY, solo_mode=True) == ["1 function has no date"]
    order.booking_details_reminded_on = TODAY
    assert reminder_messages(order, settings, today=TODAY + timedelta(days=6), solo_mode=True) == []
    assert reminder_messages(order, settings, today=TODAY + timedelta(days=7), solo_mode=True)
    event.event_date = TODAY - timedelta(days=1)
    assert reminder_messages(order, settings, today=TODAY + timedelta(days=7), solo_mode=True) == []
