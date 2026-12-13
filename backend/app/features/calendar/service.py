"""Calendar layers: what falls due on each day besides functions (payments, tasks, selection
deadlines, gallery expiries). Functions stay on `GET /calendar` in bookings; this only adds layers.
Each layer needs the capability that owns its data, and a member silently gets only the layers
they may see."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ForbiddenError, UnprocessableError
from app.core.permissions import Capability
from app.features.billing import service as billing_service
from app.features.billing.models import Invoice, InvoiceStatus, Payment
from app.features.bookings.models import Order
from app.features.calendar.schemas import CalendarItem, CalendarLayers, LayerKind
from app.features.clients.models import Client
from app.features.crm.models import Task
from app.features.gallery.models import Gallery
from app.features.studios.dependencies import StudioContext

MAX_DAYS = 92

LAYER_CAPABILITY: dict[LayerKind, Capability] = {
    "payments": Capability.BILLING_MANAGE,
    "tasks": Capability.CLIENTS_READ,
    "selection": Capability.MEDIA_MANAGE,
    "expiry": Capability.MEDIA_MANAGE,
}


def allowed_kinds(ctx: StudioContext) -> list[LayerKind]:
    return [kind for kind, cap in LAYER_CAPABILITY.items() if ctx.can(cap)]


async def layers(
    db: AsyncSession,
    ctx: StudioContext,
    start: date,
    end: date,
    kinds: list[LayerKind] | None,
    *,
    show_billing: bool,
    today: date | None = None,
) -> CalendarLayers:
    if not (ctx.can(Capability.BOOKINGS_READ_ALL) or ctx.can(Capability.BOOKINGS_READ_ASSIGNED)):
        raise ForbiddenError()
    if end < start or end - start > timedelta(days=MAX_DAYS):
        raise UnprocessableError(f"Choose a range of up to {MAX_DAYS} days.", code="invalid_range")
    allowed = [k for k in allowed_kinds(ctx) if k != "payments" or show_billing]
    wanted = [k for k in allowed if kinds is None or k in kinds]
    tz = ZoneInfo(ctx.studio.timezone)
    # Datetime layers are matched on the studio's local day.
    lo = datetime.combine(start, time.min, tzinfo=tz)
    hi = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz)
    today = today or datetime.now(tz).date()
    items: list[CalendarItem] = []

    if "payments" in wanted:
        paid = (
            select(Payment.invoice_id, func.coalesce(func.sum(Payment.amount_paise), 0).label("paid"))
            .where(Payment.studio_id == ctx.studio_id, Payment.voided_at.is_(None))
            .group_by(Payment.invoice_id)
            .subquery()
        )
        balance = billing_service.net_total() - func.coalesce(paid.c.paid, 0)
        rows = await db.execute(
            select(
                Invoice.id,
                Invoice.number,
                Invoice.due_date,
                Invoice.order_id,
                Client.id,
                Client.full_name,
                balance,
            )
            .join(Client, Client.id == Invoice.client_id)
            .outerjoin(paid, paid.c.invoice_id == Invoice.id)
            .where(
                Invoice.studio_id == ctx.studio_id,
                Invoice.status == InvoiceStatus.ISSUED,
                Invoice.due_date.between(start, end),
                balance > 0,
            )
            .order_by(Invoice.due_date, Invoice.number)
        )
        for inv_id, number, due, order_id, client_id, client_name, left in rows:
            items.append(
                CalendarItem(
                    kind="payments",
                    day=due,
                    title=f"Payment due: {number}",
                    subtitle=client_name,
                    invoice_id=inv_id,
                    order_id=order_id,
                    client_id=client_id,
                    amount_paise=int(left),
                    overdue=due is not None and due < today,
                )
            )

    if "tasks" in wanted:
        tasks = await db.execute(
            select(Task, Client.full_name, Order.title)
            .outerjoin(Client, Client.id == Task.client_id)
            .outerjoin(Order, Order.id == Task.order_id)
            .where(
                Task.studio_id == ctx.studio_id,
                Task.done_at.is_(None),
                Task.due_at >= lo,
                Task.due_at < hi,
            )
            .order_by(Task.due_at)
        )
        for task, client_name, order_title in tasks:
            assert task.due_at is not None
            day = task.due_at.astimezone(tz).date()
            items.append(
                CalendarItem(
                    kind="tasks",
                    day=day,
                    title=task.title,
                    subtitle=order_title or client_name,
                    task_id=task.id,
                    order_id=task.order_id,
                    client_id=task.client_id,
                    overdue=task.due_at < datetime.now(tz),
                )
            )

    if "selection" in wanted or "expiry" in wanted:
        base = (
            select(
                Gallery.title, Gallery.order_id, Gallery.selection_deadline, Gallery.expires_at, Order.title
            )
            .join(Order, Order.id == Gallery.order_id)
            .where(Gallery.studio_id == ctx.studio_id, Gallery.published.is_(True))
        )
        if "selection" in wanted:
            for title, order_id, deadline, _, order_title in await db.execute(
                base.where(
                    Gallery.selection_enabled.is_(True),
                    Gallery.selection_deadline >= lo,
                    Gallery.selection_deadline < hi,
                )
            ):
                items.append(
                    CalendarItem(
                        kind="selection",
                        day=deadline.astimezone(tz).date() if deadline else start,
                        title=f"Selection closes: {title}",
                        subtitle=order_title,
                        order_id=order_id,
                    )
                )
        if "expiry" in wanted:
            for title, order_id, _, expires, order_title in await db.execute(
                base.where(Gallery.expires_at >= lo, Gallery.expires_at < hi)
            ):
                items.append(
                    CalendarItem(
                        kind="expiry",
                        day=expires.astimezone(tz).date(),
                        title=f"Gallery expires: {title}",
                        subtitle=order_title,
                        order_id=order_id,
                    )
                )

    order = {k: i for i, k in enumerate(LAYER_CAPABILITY)}
    items.sort(key=lambda it: (it.day, order[it.kind], it.title))
    return CalendarLayers(kinds=allowed, items=items)
