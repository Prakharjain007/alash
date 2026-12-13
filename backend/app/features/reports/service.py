"""Reports: money by month, money owed by client, crew earnings and payments, and bookings in a
period. Read-only views over bookings, invoices, payments and expenses, with the same rules as the
client account book (issued invoices only; voided payments ignored; queries and cancelled bookings
charge nothing). Each also downloads as Excel."""

import io
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnprocessableError
from app.core.permissions import Capability
from app.features.billing import service as billing_service
from app.features.billing.models import Expense, Invoice, InvoiceStatus, Payment
from app.features.bookings.models import EventFunction, FunctionCrew, Order, OrderStatus
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.reports import schemas
from app.features.studios.dependencies import StudioContext

BOOKED = (OrderStatus.CONFIRMED, OrderStatus.COMPLETED)


def _check(ctx: StudioContext, start: date | None = None, end: date | None = None) -> None:
    ctx.require(Capability.FINANCE_READ)
    if start and end and end < start:
        raise UnprocessableError("The end date is before the start date.", code="invalid_range")


def _months(start: date, end: date) -> list[str]:
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


async def _first_dates(db: AsyncSession, ctx: StudioContext) -> dict[uuid.UUID, date | None]:
    """Each booking's first function date: when its work and money "belong"."""
    rows = await db.execute(
        select(EventFunction.order_id, func.min(EventFunction.event_date))
        .join(Order, Order.id == EventFunction.order_id)
        .where(Order.studio_id == ctx.studio_id)
        .group_by(EventFunction.order_id)
    )
    return dict(rows.all())


async def monthly(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> schemas.MonthlyReport:
    _check(ctx, start, end)

    async def by_month(column: Any, amount: Any, *where: Any) -> dict[str, int]:
        bucket = func.to_char(column, "YYYY-MM")
        rows = await db.execute(
            select(bucket, func.coalesce(func.sum(amount), 0))
            .where(column.between(start, end), *where)
            .group_by(bucket)
        )
        return {k: int(v) for k, v in rows.all()}

    invoiced = await by_month(
        Invoice.issue_date,
        billing_service.net_total(),
        Invoice.studio_id == ctx.studio_id,
        Invoice.status == InvoiceStatus.ISSUED,
    )
    received = await by_month(
        Payment.paid_on, Payment.amount_paise, Payment.studio_id == ctx.studio_id, Payment.voided_at.is_(None)
    )
    spent = await by_month(Expense.spent_on, Expense.amount_paise, Expense.studio_id == ctx.studio_id)
    firsts = await _first_dates(db, ctx)
    bookings: dict[str, int] = defaultdict(int)
    booked_value: dict[str, int] = defaultdict(int)
    for order in await db.scalars(
        select(Order).where(Order.studio_id == ctx.studio_id, Order.status.in_(BOOKED))
    ):
        when = firsts.get(order.id) or order.created_at.date()
        if start <= when <= end:
            key = when.strftime("%Y-%m")
            bookings[key] += 1
            booked_value[key] += order.total_amount_paise or 0
    rows = [
        schemas.MonthRow(
            month=m,
            bookings=bookings.get(m, 0),
            booked_paise=booked_value.get(m, 0),
            invoiced_paise=invoiced.get(m, 0),
            received_paise=received.get(m, 0),
            expenses_paise=spent.get(m, 0),
            net_paise=received.get(m, 0) - spent.get(m, 0),
        )
        for m in _months(start, end)
    ]
    # "All time" starts long before the studio did: skip the empty months at the start.
    while rows and not any(
        (rows[0].bookings, rows[0].invoiced_paise, rows[0].received_paise, rows[0].expenses_paise)
    ):
        rows.pop(0)
    return schemas.MonthlyReport(start=start, end=end, rows=rows)


async def dues(db: AsyncSession, ctx: StudioContext) -> schemas.DuesReport:
    """What each client still owes, today. Same rules as the client account book."""
    _check(ctx)
    invoiced: dict[uuid.UUID, int] = defaultdict(int)
    invoiced_orders: set[uuid.UUID] = set()
    for client_id, order_id, total in await db.execute(
        select(Invoice.client_id, Invoice.order_id, billing_service.net_total()).where(
            Invoice.studio_id == ctx.studio_id, Invoice.status == InvoiceStatus.ISSUED
        )
    ):
        invoiced[client_id] += int(total)
        if order_id:
            invoiced_orders.add(order_id)
    agreed: dict[uuid.UUID, int] = defaultdict(int)
    for order_id, client_id, total in await db.execute(
        select(Order.id, Order.client_id, Order.total_amount_paise).where(
            Order.studio_id == ctx.studio_id, Order.status.in_(BOOKED), Order.total_amount_paise > 0
        )
    ):
        if order_id not in invoiced_orders:
            agreed[client_id] += int(total)
    received: dict[uuid.UUID, int] = defaultdict(int)
    last_paid: dict[uuid.UUID, date] = {}
    for client_id, amount, paid_on in await db.execute(
        select(Payment.client_id, Payment.amount_paise, Payment.paid_on).where(
            Payment.studio_id == ctx.studio_id, Payment.voided_at.is_(None)
        )
    ):
        received[client_id] += int(amount)
        last_paid[client_id] = max(last_paid.get(client_id, paid_on), paid_on)
    ids = set(invoiced) | set(agreed)
    clients = {
        c.id: c
        for c in await db.scalars(select(Client).where(Client.studio_id == ctx.studio_id, Client.id.in_(ids)))
    }
    rows = []
    for cid in ids:
        charged = invoiced.get(cid, 0) + agreed.get(cid, 0)
        balance = charged - received.get(cid, 0)
        if balance <= 0 or cid not in clients:
            continue
        rows.append(
            schemas.DueRow(
                client_id=cid,
                client_name=clients[cid].full_name,
                phone=clients[cid].phone,
                charged_paise=charged,
                received_paise=received.get(cid, 0),
                balance_paise=balance,
                last_payment_on=last_paid.get(cid),
            )
        )
    rows.sort(key=lambda r: -r.balance_paise)
    return schemas.DuesReport(rows=rows, total_paise=sum(r.balance_paise for r in rows))


async def crew(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> schemas.CrewReport:
    """Each crew member's work in the period: functions, what they earned (their fee at each
    function), what was paid to them (crew expenses) and what's still owed."""
    _check(ctx, start, end)
    worked: dict[uuid.UUID, int] = defaultdict(int)
    earned: dict[uuid.UUID, int] = defaultdict(int)
    for crew_id, fee in await db.execute(
        select(FunctionCrew.crew_member_id, FunctionCrew.fee_paise)
        .join(EventFunction, EventFunction.id == FunctionCrew.function_id)
        .join(Order, Order.id == EventFunction.order_id)
        .where(
            FunctionCrew.studio_id == ctx.studio_id,
            Order.status.in_(BOOKED),
            EventFunction.event_date.between(start, end),
        )
    ):
        worked[crew_id] += 1
        earned[crew_id] += int(fee or 0)
    paid: dict[uuid.UUID, int] = defaultdict(int)
    for paid_to, amount in await db.execute(
        select(Expense.crew_member_id, func.sum(Expense.amount_paise))
        .where(
            Expense.studio_id == ctx.studio_id,
            Expense.crew_member_id.is_not(None),
            Expense.spent_on.between(start, end),
        )
        .group_by(Expense.crew_member_id)
    ):
        if paid_to is not None:
            paid[paid_to] = int(amount)
    ids = set(worked) | set(paid)
    members = {
        m.id: m
        for m in await db.scalars(
            select(CrewMember).where(CrewMember.studio_id == ctx.studio_id, CrewMember.id.in_(ids))
        )
    }
    rows = [
        schemas.CrewRow(
            crew_member_id=cid,
            name=members[cid].name,
            role=members[cid].role,
            functions=worked.get(cid, 0),
            earned_paise=earned.get(cid, 0),
            paid_paise=paid.get(cid, 0),
            owed_paise=earned.get(cid, 0) - paid.get(cid, 0),
        )
        for cid in ids
        if cid in members
    ]
    rows.sort(key=lambda r: (-r.owed_paise, r.name))
    return schemas.CrewReport(start=start, end=end, rows=rows)


async def bookings(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> schemas.BookingsReport:
    """Bookings and queries whose first function falls in the period, with money received."""
    _check(ctx, start, end)
    firsts = await _first_dates(db, ctx)
    orders = [
        o
        for o in await db.scalars(select(Order).where(Order.studio_id == ctx.studio_id))
        if start <= (firsts.get(o.id) or o.created_at.date()) <= end
    ]
    received: dict[uuid.UUID, int] = defaultdict(int)
    if orders:
        for order_id, amount in await db.execute(
            select(Payment.order_id, func.sum(Payment.amount_paise))
            .where(Payment.order_id.in_([o.id for o in orders]), Payment.voided_at.is_(None))
            .group_by(Payment.order_id)
        ):
            if order_id is not None:
                received[order_id] = int(amount)
    clients = {
        c.id: c.full_name
        for c in await db.scalars(
            select(Client).where(
                Client.studio_id == ctx.studio_id, Client.id.in_({o.client_id for o in orders})
            )
        )
    }
    rows = [
        schemas.BookingRow(
            order_id=o.id,
            title=o.title,
            client_name=clients.get(o.client_id, ""),
            status=o.status,
            first_date=firsts.get(o.id),
            total_paise=o.total_amount_paise or 0,
            received_paise=received.get(o.id, 0),
            balance_paise=(o.total_amount_paise or 0) - received.get(o.id, 0) if o.status in BOOKED else 0,
        )
        for o in orders
    ]
    rows.sort(key=lambda r: (r.first_date or date.max, r.title))
    return schemas.BookingsReport(start=start, end=end, rows=rows)


# --- Excel ------------------------------------------------------------------------------------


def _rupees(paise: int) -> float:
    return round(paise / 100, 2)


def _xlsx(title: str, headers: list[str], rows: Sequence[Sequence[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = title[:31]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        # A cell starting with = + - @ would run as a formula in Excel; keep text as text.
        ws.append([f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for v in row])
    for column in ws.columns:
        width = max(len(str(c.value or "")) for c in column)
        ws.column_dimensions[column[0].column_letter].width = min(max(10, width + 2), 40)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


async def xlsx(
    db: AsyncSession, ctx: StudioContext, name: schemas.ReportName, start: date, end: date
) -> bytes:
    if name in ("receivables", "pnl"):
        from app.features.reports import finance

        if name == "receivables":
            return await finance.receivables_xlsx(db, ctx)
        return await finance.pnl_xlsx(db, ctx, start, end)
    if name == "monthly":
        m = await monthly(db, ctx, start, end)
        return _xlsx(
            "Monthly",
            ["Month", "Bookings", "Booked value", "Invoiced", "Received", "Spent", "Net"],
            [
                [
                    r.month,
                    r.bookings,
                    _rupees(r.booked_paise),
                    _rupees(r.invoiced_paise),
                    _rupees(r.received_paise),
                    _rupees(r.expenses_paise),
                    _rupees(r.net_paise),
                ]
                for r in m.rows
            ],
        )
    if name == "dues":
        d = await dues(db, ctx)
        return _xlsx(
            "Money owed",
            ["Client", "Mobile", "Charged", "Received", "Balance", "Last payment"],
            [
                [
                    r.client_name,
                    r.phone or "",
                    _rupees(r.charged_paise),
                    _rupees(r.received_paise),
                    _rupees(r.balance_paise),
                    r.last_payment_on,
                ]
                for r in d.rows
            ],
        )
    if name == "crew":
        c = await crew(db, ctx, start, end)
        return _xlsx(
            "Crew",
            ["Crew member", "Role", "Functions", "Earned", "Paid", "Still owed"],
            [
                [
                    r.name,
                    r.role,
                    r.functions,
                    _rupees(r.earned_paise),
                    _rupees(r.paid_paise),
                    _rupees(r.owed_paise),
                ]
                for r in c.rows
            ],
        )
    b = await bookings(db, ctx, start, end)
    return _xlsx(
        "Bookings",
        ["Booking", "Client", "Stage", "First date", "Total", "Received", "Balance"],
        [
            [
                r.title,
                r.client_name,
                r.status,
                r.first_date,
                _rupees(r.total_paise),
                _rupees(r.received_paise),
                _rupees(r.balance_paise),
            ]
            for r in b.rows
        ],
    )
