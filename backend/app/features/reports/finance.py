"""Receivables ageing (B9), the year view (R5) and the studio-level monthly P&L (R6).

Same money rules as the other reports: issued invoices only, voided payments ignored, queries and
cancelled bookings charge nothing. Money is integer paise (cents for US studios); "today" is the
studio's own date. The P&L is for the whole studio by month; there is no figure per booking.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnprocessableError
from app.core.region import region_of
from app.features.billing import service as billing_service
from app.features.billing.models import (
    Expense,
    Invoice,
    InvoiceStatus,
    Overhead,
    Payment,
    PaymentPlanItem,
)
from app.features.billing.overheads import CATEGORY_LABELS, category_names
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.clients.service import studio_today
from app.features.reports import schemas
from app.features.reports.service import BOOKED, _check, _first_dates, _months
from app.features.studios.dependencies import StudioContext

MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEK_DAYS = 7

# --- receivables (B9) -------------------------------------------------------------------------


@dataclass
class _Due:
    label: str
    due_on: date | None
    amount: int
    position: int = 0


def _fill(dues: list[_Due], received: int) -> list[tuple[_Due, int]]:
    """What is still unpaid on each due amount: received money fills them in due order (dated by
    date, undated last), the same rule as the payment plan."""
    left = received
    out = []
    for due in sorted(dues, key=lambda d: (d.due_on is None, d.due_on or date.max, d.position)):
        paid = min(left, due.amount)
        left -= paid
        if due.amount - paid > 0:
            out.append((due, due.amount - paid))
    return out


def _bucket(row: schemas.Ageing, amount: int, due_on: date | None, today: date) -> int:
    """Adds the amount to its ageing bucket; returns the days overdue."""
    days = (today - due_on).days if due_on is not None else 0
    if days <= 0:
        row.not_due_paise += amount
    elif days <= 30:
        row.d0_30_paise += amount
    elif days <= 60:
        row.d31_60_paise += amount
    elif days <= 90:
        row.d61_90_paise += amount
    else:
        row.d90_plus_paise += amount
    row.total_paise += amount
    return max(days, 0)


async def receivables(db: AsyncSession, ctx: StudioContext) -> schemas.ReceivablesReport:
    """Everything still owed, per booking, aged by how long each part has been overdue. Due dates
    come from the payment plan where there is one, else the booking's issued invoices, else the
    booking's first function date (the balance is due by the wedding)."""
    _check(ctx)
    today = studio_today(ctx)
    sid = ctx.studio_id

    invoices = (
        await db.execute(
            select(
                Invoice.id,
                Invoice.order_id,
                Invoice.client_id,
                Invoice.number,
                Invoice.issue_date,
                Invoice.due_date,
                billing_service.net_total().label("total_paise"),
            ).where(Invoice.studio_id == sid, Invoice.status == InvoiceStatus.ISSUED)
        )
    ).all()
    invoice_order = {i.id: i.order_id for i in invoices}

    order_paid: dict[uuid.UUID, int] = defaultdict(int)
    invoice_paid: dict[uuid.UUID, int] = defaultdict(int)
    for order_id, invoice_id, amount in await db.execute(
        select(Payment.order_id, Payment.invoice_id, Payment.amount_paise).where(
            Payment.studio_id == sid, Payment.voided_at.is_(None)
        )
    ):
        owner = order_id or (invoice_order.get(invoice_id) if invoice_id else None)
        if owner is not None:
            order_paid[owner] += int(amount)
        elif invoice_id is not None:
            invoice_paid[invoice_id] += int(amount)

    plan: dict[uuid.UUID, list[PaymentPlanItem]] = defaultdict(list)
    for item in await db.scalars(select(PaymentPlanItem).where(PaymentPlanItem.studio_id == sid)):
        plan[item.order_id].append(item)

    order_invoices: dict[uuid.UUID, list[_Due]] = defaultdict(list)
    standalone = []
    for inv in invoices:
        due = _Due(inv.number, inv.due_date or inv.issue_date, int(inv.total_paise))
        if inv.order_id is None:
            standalone.append((inv, due))
        else:
            order_invoices[inv.order_id].append(due)

    orders = list(
        await db.scalars(
            select(Order).where(
                Order.studio_id == sid,
                (Order.status.in_(BOOKED) & (Order.total_amount_paise > 0))
                | Order.id.in_(list(order_invoices)),
            )
        )
    )
    firsts = await _first_dates(db, ctx)
    client_ids = {o.client_id for o in orders} | {inv.client_id for inv, _ in standalone}
    clients = {
        c.id: c
        for c in await db.scalars(select(Client).where(Client.studio_id == sid, Client.id.in_(client_ids)))
    }

    rows: list[schemas.ReceivableRow] = []
    week: list[schemas.DueSoon] = []
    week_end = today + timedelta(days=WEEK_DAYS - 1)

    def add(
        *,
        order_id: uuid.UUID | None,
        invoice_id: uuid.UUID | None,
        title: str,
        client_id: uuid.UUID,
        phone: str | None,
        basis: schemas.DueBasis,
        charged: int,
        received: int,
        dues: list[_Due],
    ) -> None:
        client = clients.get(client_id)
        if client is None:
            return
        unpaid = _fill(dues, received)
        if not unpaid:
            return
        row = schemas.ReceivableRow(
            order_id=order_id,
            invoice_id=invoice_id,
            title=title,
            client_id=client_id,
            client_name=client.full_name,
            phone=client.phone or phone,
            basis=basis,
            charged_paise=charged,
            received_paise=received,
        )
        for due, amount in unpaid:
            days = _bucket(row, amount, due.due_on, today)
            if days > row.days_overdue:
                row.days_overdue = days
                row.oldest_due_on = due.due_on
        rows.append(row)
        for due, amount in unpaid:
            if due.due_on is not None and today <= due.due_on <= week_end:
                week.append(
                    schemas.DueSoon(
                        order_id=order_id,
                        invoice_id=invoice_id,
                        title=title,
                        client_id=client_id,
                        client_name=client.full_name,
                        phone=row.phone,
                        label=due.label,
                        due_on=due.due_on,
                        amount_paise=amount,
                        charged_paise=charged,
                        received_paise=received,
                        balance_paise=row.total_paise,
                    )
                )

    for order in orders:
        booked = order.status in BOOKED
        received = order_paid.get(order.id, 0)
        items = plan.get(order.id, [])
        if booked and items:
            dues = [_Due(i.label, i.due_on, i.amount_paise, i.position) for i in items]
            planned = sum(i.amount_paise for i in items)
            if order.total_amount_paise > planned:
                dues.append(_Due("Rest of the balance", None, order.total_amount_paise - planned, 10_000))
            basis: schemas.DueBasis = "plan"
            charged = max(order.total_amount_paise, planned)
        elif order_invoices.get(order.id):
            dues = order_invoices[order.id]
            basis = "invoice"
            charged = sum(d.amount for d in dues)
        elif booked:
            dues = [_Due("Balance", firsts.get(order.id), order.total_amount_paise)]
            basis = "booking"
            charged = order.total_amount_paise
        else:
            continue
        add(
            order_id=order.id,
            invoice_id=None,
            title=order.title,
            client_id=order.client_id,
            phone=order.couple_phone,
            basis=basis,
            charged=charged,
            received=received,
            dues=dues,
        )
    for inv, due in standalone:
        add(
            order_id=None,
            invoice_id=inv.id,
            title=f"Invoice {inv.number}",
            client_id=inv.client_id,
            phone=None,
            basis="invoice",
            charged=due.amount,
            received=invoice_paid.get(inv.id, 0),
            dues=[due],
        )

    rows.sort(key=lambda r: (-r.days_overdue, -r.total_paise, r.title))
    week.sort(key=lambda d: (d.due_on, d.title))
    totals = schemas.Ageing()
    for r in rows:
        totals.not_due_paise += r.not_due_paise
        totals.d0_30_paise += r.d0_30_paise
        totals.d31_60_paise += r.d31_60_paise
        totals.d61_90_paise += r.d61_90_paise
        totals.d90_plus_paise += r.d90_plus_paise
        totals.total_paise += r.total_paise
    return schemas.ReceivablesReport(
        as_of=today,
        rows=rows,
        totals=totals,
        due_this_week=week,
        due_this_week_paise=sum(d.amount_paise for d in week),
    )


# --- year view (R5) ---------------------------------------------------------------------------


def year_bounds(country: str | None, year: int) -> tuple[date, date]:
    """The studio's reporting year that starts in `year`: April to March for Indian studios (the
    financial year), January to December elsewhere."""
    start_month = 4 if region_of(country).country == "IN" else 1
    start = date(year, start_month, 1)
    end = date(year + 1, start_month, 1) - timedelta(days=1)
    return start, end


def current_year(country: str | None, today: date) -> int:
    if region_of(country).country == "IN":
        return today.year if today.month >= 4 else today.year - 1
    return today.year


def year_label(country: str | None, year: int) -> str:
    if region_of(country).country == "IN":
        return f"FY {year}-{(year + 1) % 100:02d}"
    return str(year)


async def year(db: AsyncSession, ctx: StudioContext, year_start: int | None = None) -> schemas.YearReport:
    """This year against the one before, month by month and by where clients came from."""
    _check(ctx)
    country = ctx.studio.country
    this = year_start if year_start is not None else current_year(country, studio_today(ctx))
    if not 2000 <= this <= 2100:
        raise UnprocessableError("Pick a year between 2000 and 2100.", code="invalid_year")
    start, end = year_bounds(country, this)
    last_start, _ = year_bounds(country, this - 1)

    firsts = await _first_dates(db, ctx)
    bookings: dict[str, int] = defaultdict(int)
    booked: dict[str, int] = defaultdict(int)
    by_source: dict[str, list[int]] = {}
    source_names: dict[str, str] = {}
    orders = (
        await db.execute(
            select(Order.id, Order.created_at, Order.total_amount_paise, Client.source)
            .join(Client, Client.id == Order.client_id)
            .where(Order.studio_id == ctx.studio_id, Order.status.in_(BOOKED))
        )
    ).all()
    for order_id, created_at, total, source in orders:
        when = firsts.get(order_id) or created_at.date()
        if not last_start <= when <= end:
            continue
        key = when.strftime("%Y-%m")
        bookings[key] += 1
        booked[key] += int(total or 0)
        name = (source or "").strip() or "Not recorded"
        norm = name.lower()
        source_names.setdefault(norm, name)
        slot = by_source.setdefault(norm, [0, 0, 0, 0])
        offset = 0 if when >= start else 2
        slot[offset] += 1
        slot[offset + 1] += int(total or 0)

    bucket = func.to_char(Payment.paid_on, "YYYY-MM")
    received = {
        k: int(v)
        for k, v in await db.execute(
            select(bucket, func.coalesce(func.sum(Payment.amount_paise), 0))
            .where(
                Payment.studio_id == ctx.studio_id,
                Payment.voided_at.is_(None),
                Payment.paid_on.between(last_start, end),
            )
            .group_by(bucket)
        )
    }

    months = []
    for this_key, last_key in zip(
        _months(start, end), _months(last_start, start - timedelta(days=1)), strict=True
    ):
        months.append(
            schemas.YearMonth(
                label=MONTH_NAMES[int(this_key[5:]) - 1],
                this_month=this_key,
                last_month=last_key,
                bookings=bookings.get(this_key, 0),
                booked_paise=booked.get(this_key, 0),
                received_paise=received.get(this_key, 0),
                last_bookings=bookings.get(last_key, 0),
                last_booked_paise=booked.get(last_key, 0),
                last_received_paise=received.get(last_key, 0),
            )
        )

    def totals(n: int, value: int, got: int) -> schemas.YearTotals:
        return schemas.YearTotals(
            bookings=n, booked_paise=value, received_paise=got, average_paise=value // n if n else 0
        )

    sources = [
        schemas.SourceRow(
            source=source_names[k],
            bookings=v[0],
            booked_paise=v[1],
            last_bookings=v[2],
            last_booked_paise=v[3],
        )
        for k, v in by_source.items()
    ]
    sources.sort(key=lambda s: (-s.booked_paise, -s.bookings, s.source.lower()))
    return schemas.YearReport(
        kind="financial" if region_of(country).country == "IN" else "calendar",
        label=year_label(country, this),
        last_label=year_label(country, this - 1),
        start=start,
        end=end,
        months=months,
        this=totals(
            sum(m.bookings for m in months),
            sum(m.booked_paise for m in months),
            sum(m.received_paise for m in months),
        ),
        last=totals(
            sum(m.last_bookings for m in months),
            sum(m.last_booked_paise for m in months),
            sum(m.last_received_paise for m in months),
        ),
        sources=sources,
    )


# --- studio P&L (R6) --------------------------------------------------------------------------


def _key(category: str, custom_id: uuid.UUID | None) -> str:
    return f"custom:{custom_id}" if custom_id else category


def overhead_in_month(o: Overhead, month_start: date) -> bool:
    return o.starts_on <= month_start and (o.ends_on is None or month_start <= o.ends_on)


async def pnl(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> schemas.PnlReport:
    """The studio's money by month: received, minus recorded expenses and fixed overheads, by
    category. Studio level only."""
    _check(ctx, start, end)
    sid = ctx.studio_id
    # Months that haven't happened yet would only show overheads not yet paid: stop at today.
    end = min(end, studio_today(ctx))
    keys = _months(start, end) if start <= end else []

    pay_bucket = func.to_char(Payment.paid_on, "YYYY-MM")
    received = {
        k: int(v)
        for k, v in await db.execute(
            select(pay_bucket, func.coalesce(func.sum(Payment.amount_paise), 0))
            .where(Payment.studio_id == sid, Payment.voided_at.is_(None), Payment.paid_on.between(start, end))
            .group_by(pay_bucket)
        )
    }
    exp_bucket = func.to_char(Expense.spent_on, "YYYY-MM")
    spent: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    expenses: dict[str, int] = defaultdict(int)
    for month, category, custom_id, amount in await db.execute(
        select(exp_bucket, Expense.category, Expense.custom_category_id, func.sum(Expense.amount_paise))
        .where(Expense.studio_id == sid, Expense.spent_on.between(start, end))
        .group_by(exp_bucket, Expense.category, Expense.custom_category_id)
    ):
        spent[month][_key(category, custom_id)] += int(amount)
        expenses[month] += int(amount)

    fixed = await db.scalars(select(Overhead).where(Overhead.studio_id == sid))
    overhead_list = list(fixed)
    overheads: dict[str, int] = defaultdict(int)
    for key in keys:
        month_start = date(int(key[:4]), int(key[5:]), 1)
        for o in overhead_list:
            if overhead_in_month(o, month_start):
                spent[key][_key(o.category, o.custom_category_id)] += o.amount_paise
                overheads[key] += o.amount_paise

    rows = []
    for key in keys:
        out = expenses.get(key, 0) + overheads.get(key, 0)
        rows.append(
            schemas.PnlMonth(
                month=key,
                received_paise=received.get(key, 0),
                expenses_paise=expenses.get(key, 0),
                overheads_paise=overheads.get(key, 0),
                spent_paise=out,
                net_paise=received.get(key, 0) - out,
                by_category=dict(spent.get(key, {})),
            )
        )
    # "All time" starts long before the studio did: skip the empty months at the start.
    while rows and not (rows[0].received_paise or rows[0].spent_paise):
        rows.pop(0)

    names = await category_names(db, sid)
    totals: dict[str, int] = defaultdict(int)
    for r in rows:
        for k, v in r.by_category.items():
            totals[k] += v

    def label(key: str) -> str:
        if key.startswith("custom:"):
            return names.get(uuid.UUID(key[7:]), "Other")
        return CATEGORY_LABELS.get(key, key.title())

    categories = [schemas.PnlCategory(key=k, label=label(k), total_paise=v) for k, v in totals.items() if v]
    categories.sort(key=lambda c: (-c.total_paise, c.label))
    this_month = studio_today(ctx).replace(day=1)
    return schemas.PnlReport(
        start=start,
        end=end,
        months=rows,
        categories=categories,
        received_paise=sum(r.received_paise for r in rows),
        spent_paise=sum(r.spent_paise for r in rows),
        net_paise=sum(r.net_paise for r in rows),
        monthly_overhead_paise=sum(o.amount_paise for o in overhead_list if overhead_in_month(o, this_month)),
    )


# --- Excel ------------------------------------------------------------------------------------


async def receivables_xlsx(db: AsyncSession, ctx: StudioContext) -> bytes:
    from app.features.reports.service import _rupees, _xlsx

    r = await receivables(db, ctx)
    basis = {"plan": "Payment plan", "invoice": "Invoices", "booking": "First function date"}
    return _xlsx(
        "Receivables",
        [
            "Booking",
            "Client",
            "Mobile",
            "Due dates from",
            "Charged",
            "Received",
            "Not yet due",
            "0-30 days",
            "31-60 days",
            "61-90 days",
            "90+ days",
            "Balance",
            "Oldest overdue",
        ],
        [
            [
                row.title,
                row.client_name,
                row.phone or "",
                basis[row.basis],
                _rupees(row.charged_paise),
                _rupees(row.received_paise),
                _rupees(row.not_due_paise),
                _rupees(row.d0_30_paise),
                _rupees(row.d31_60_paise),
                _rupees(row.d61_90_paise),
                _rupees(row.d90_plus_paise),
                _rupees(row.total_paise),
                row.oldest_due_on,
            ]
            for row in r.rows
        ]
        + [
            [
                "Total",
                "",
                "",
                "",
                "",
                "",
                _rupees(r.totals.not_due_paise),
                _rupees(r.totals.d0_30_paise),
                _rupees(r.totals.d31_60_paise),
                _rupees(r.totals.d61_90_paise),
                _rupees(r.totals.d90_plus_paise),
                _rupees(r.totals.total_paise),
                None,
            ]
        ],
    )


async def pnl_xlsx(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> bytes:
    from app.features.reports.service import _rupees, _xlsx

    p = await pnl(db, ctx, start, end)
    return _xlsx(
        "Studio P&L",
        ["Month", "Received", *[c.label for c in p.categories], "Spent", "Net"],
        [
            [
                m.month,
                _rupees(m.received_paise),
                *[_rupees(m.by_category.get(c.key, 0)) for c in p.categories],
                _rupees(m.spent_paise),
                _rupees(m.net_paise),
            ]
            for m in p.months
        ],
    )


async def year_xlsx(db: AsyncSession, ctx: StudioContext, year_start: int | None) -> tuple[str, bytes]:
    """The year's figures as the Excel file the studio hands its CA (a plan feature)."""
    from app.features.reports.service import _rupees, _xlsx
    from app.features.subscriptions import entitlements

    await entitlements.require(db, ctx.studio_id, entitlements.Feature.FINANCE_REPORTS)
    y = await year(db, ctx, year_start)
    rows: list[list[object]] = [
        [
            m.label,
            m.bookings,
            _rupees(m.booked_paise),
            _rupees(m.received_paise),
            m.last_bookings,
            _rupees(m.last_booked_paise),
            _rupees(m.last_received_paise),
        ]
        for m in y.months
    ]
    rows.append(
        [
            "Total",
            y.this.bookings,
            _rupees(y.this.booked_paise),
            _rupees(y.this.received_paise),
            y.last.bookings,
            _rupees(y.last.booked_paise),
            _rupees(y.last.received_paise),
        ]
    )
    rows.append(
        ["Average booking", "", _rupees(y.this.average_paise), "", "", _rupees(y.last.average_paise), ""]
    )
    rows.append([])
    rows.append(
        [
            "Source",
            f"Bookings {y.label}",
            f"Booked {y.label}",
            "",
            f"Bookings {y.last_label}",
            f"Booked {y.last_label}",
            "",
        ]
    )
    rows.extend(
        [s.source, s.bookings, _rupees(s.booked_paise), "", s.last_bookings, _rupees(s.last_booked_paise), ""]
        for s in y.sources
    )
    headers = [
        "Month",
        f"Bookings {y.label}",
        f"Booked {y.label}",
        f"Received {y.label}",
        f"Bookings {y.last_label}",
        f"Booked {y.last_label}",
        f"Received {y.last_label}",
    ]
    return y.label.replace(" ", "-"), _xlsx("Year view", headers, rows)
