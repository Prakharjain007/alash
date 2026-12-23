"""Read-only AI search. Calculations use the same live totals as Slate's billing page."""

import asyncio
import re
from contextlib import nullcontext
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ConflictError, ServiceUnavailableError
from app.core.permissions import Capability
from app.features.assistant import runtime
from app.features.assistant.provider import draft_response
from app.features.assistant.schemas import ChatInput
from app.features.assistant.service import deterministic_reply
from app.features.billing import service as billing
from app.features.billing.models import Invoice, InvoiceStatus, Payment
from app.features.bookings.models import EventFunction, Order, OrderStatus
from app.features.clients.models import Client
from app.features.clients.service import studio_today
from app.features.crm.models import Lead, Task
from app.features.search.retrieval import requested_kinds, retrieve, words
from app.features.search.schemas import SearchAnswer, SearchSource
from app.features.studios.dependencies import StudioContext
from app.features.subscriptions import ai_credits

NO_EVIDENCE = "I could not find accessible studio records that answer this question."
_RANGE = re.compile(r"\b(?:this month|last month|this year|last year|today|all time|next 7 days|next week)\b")
_DATE_PAIR = re.compile(r"\b(?:from|between) (\d{4}-\d{2}-\d{2}) (?:to|and) (\d{4}-\d{2}-\d{2})\b")
_FINANCE = re.compile(
    r"(?:"
    r"(?:how much (?:did (?:we|i) |(?:have|has) (?:we|i|the studio) |(?:was|were) )?)?"
    r"(?:we |i |our |the studio )?"
    r"(?:collect(?:ed)?|receiv(?:e|ed)|paid|invoic(?:e|ed)|spent|spend|earn(?:ed)?)"
    r"(?: in)?|"
    r"(?:what (?:is|was|are|were) )?(?:our |the |studio )?(?:total |net )?"
    r"(?:invoice (?:value|total)|invoices|payments(?: received)?|collections|expenses|"
    r"cash flow|cash difference|outstanding(?: balance)?|billing summary)"
    r")"
)
_AGGREGATE = re.compile(r"\b(?:how (?:many|much)|count|total|sum|average|median|percentage|calculate)\b")


def date_range(question: str, today: date) -> tuple[date, date] | None:
    if match := _DATE_PAIR.search(question):
        try:
            start, end = (date.fromisoformat(value) for value in match.groups())
            return (start, end) if start <= end else None
        except ValueError:
            return None
    period = _RANGE.search(question)
    if not period:
        return None
    match period[0]:
        case "today":
            return today, today
        case "all time":
            return date(1, 1, 1), today
        case "next 7 days":
            return today, today + timedelta(days=6)
        case "next week":
            monday = today + timedelta(days=7 - today.weekday())
            return monday, monday + timedelta(days=6)
        case "this year":
            return today.replace(month=1, day=1), today
        case "last year":
            return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)
        case "this month":
            return today.replace(day=1), today
        case _:
            end = today.replace(day=1) - timedelta(days=1)
            return end.replace(day=1), end


def inr(paise: int) -> str:
    return f"\u20b9{Decimal(paise) / 100:,.2f}"


async def finance_answer(
    db: AsyncSession, ctx: StudioContext, question: str, *, show_billing: bool
) -> SearchAnswer | None:
    metric = _DATE_PAIR.sub("", _RANGE.sub("", question)).strip()
    metric = re.sub(r"^(?:show(?: me)?|give me|calculate|summarize)\s+", "", metric)
    metric = re.sub(r"\s+(?:for|during|in|on)$", "", metric)
    if not _FINANCE.fullmatch(metric):
        return None
    # Bare entity names belong to navigation and records, including if entered via the API.
    if question in {"paid", "invoices", "payments", "expenses", "collections"}:
        return None
    if re.search(r"\b(?:paid|earn(?:ed)?)\b", metric):
        return SearchAnswer(
            answer="Do you mean payments received, recorded expenses, or the cash difference?"
        )
    if not show_billing:
        return SearchAnswer(answer="Open Billing and unlock it with an account that can manage billing.")
    today = studio_today(ctx)
    period = date_range(question, today)
    if "outstanding" in metric:
        if (_RANGE.search(question) and "all time" not in question) or _DATE_PAIR.search(question):
            return SearchAnswer(
                answer="Slate provides the current outstanding balance across all issued invoices."
            )
        period = today, today
    if not period:
        return SearchAnswer(
            answer="Which dates should I use? Try this month, last month, or an ISO date range."
        )
    start, end = period
    totals = await billing.summary(db, ctx, start, end)
    if "outstanding" in metric:
        answer = f"Current outstanding on issued invoices is **{inr(totals.outstanding_paise)}**."
    else:
        prefix = f"From {start.isoformat()} through {end.isoformat()}"
        received, expenses, invoiced = totals.received_paise, totals.expenses_paise, totals.invoiced_paise
        if "cash" in metric or "billing summary" in metric:
            answer = (
                f"{prefix}, issued invoices totalled **{inr(invoiced)}**, payments received were "
                f"**{inr(received)}**, and recorded expenses were **{inr(expenses)}**. "
                f"Payments received minus recorded expenses were **{inr(received - expenses)}**."
            )
        elif re.search(r"\b(?:expenses|spent|spend|paid)\b", metric):
            answer = f"{prefix}, recorded expenses were **{inr(expenses)}**."
        elif "invoic" in metric:
            answer = f"{prefix}, issued invoices totalled **{inr(invoiced)}**."
        else:
            answer = f"{prefix}, payments received were **{inr(received)}**."
    return SearchAnswer(answer=answer, sources=[SearchSource(title="Billing summary", href="/billing")])


_DUES = re.compile(
    r"\b(?:owe[sd]?|owing|dues?|unpaid|balance due|balances? (?:left|pending|remaining)|"
    r"pending (?:payments?|amounts?|balances?)|yet to pay|not (?:yet )?paid|(?:have|has)n'?t paid|"
    r"outstanding|overdue (?:invoices?|payments?))\b"
)
DUES_SHOWN = 10


async def dues_answer(
    db: AsyncSession, ctx: StudioContext, question: str, *, show_billing: bool
) -> SearchAnswer | None:
    """Who still owes the studio: issued invoices less credit notes and payments, per client."""
    if not _DUES.search(question):
        return None
    billing_link = SearchSource(title="Billing", href="/billing")
    if not show_billing:
        return SearchAnswer(
            answer="Open Billing and unlock it with an account that can manage billing.",
            sources=[billing_link],
        )
    paid = (
        select(func.coalesce(func.sum(Payment.amount_paise), 0))
        .where(Payment.invoice_id == Invoice.id, Payment.voided_at.is_(None))
        .correlate(Invoice)
        .scalar_subquery()
    )
    per_invoice = (
        select(
            Invoice.client_id.label("client_id"),
            Invoice.due_date.label("due_date"),
            (billing.net_total() - paid).label("balance"),
        )
        .where(Invoice.studio_id == ctx.studio_id, Invoice.status == InvoiceStatus.ISSUED)
        .subquery()
    )
    due = func.sum(per_invoice.c.balance).label("due")
    rows = (
        await db.execute(
            select(
                Client.id,
                Client.full_name,
                due,
                func.count().label("invoices"),
                func.min(per_invoice.c.due_date).label("oldest"),
            )
            .join(Client, Client.id == per_invoice.c.client_id)
            .where(per_invoice.c.balance > 0, Client.studio_id == ctx.studio_id)
            .group_by(Client.id, Client.full_name)
            .order_by(due.desc())
        )
    ).all()
    if not rows:
        return SearchAnswer(
            answer="Nobody owes you anything: every issued invoice is paid.", sources=[billing_link]
        )
    today = studio_today(ctx)
    total = sum(int(row.due) for row in rows)
    lines = []
    for row in rows[:DUES_SHOWN]:
        count = "1 invoice" if row.invoices == 1 else f"{row.invoices} invoices"
        late = " · overdue" if row.oldest is not None and row.oldest < today else ""
        lines.append(f"- **{row.full_name}**: {inr(int(row.due))} ({count}{late})")
    people = "1 client owes" if len(rows) == 1 else f"{len(rows)} clients owe"
    more = f"\n\nAnd {len(rows) - DUES_SHOWN} more in Billing." if len(rows) > DUES_SHOWN else ""
    return SearchAnswer(
        answer=f"{people} you **{inr(total)}** in total.\n\n" + "\n".join(lines) + more,
        sources=[SearchSource(title=row.full_name, href=f"/clients/{row.id}") for row in rows[:4]]
        + [billing_link],
    )


async def operation_count(db: AsyncSession, ctx: StudioContext, question: str) -> SearchAnswer | None:
    if re.fullmatch(
        r"how many (?:(?:open|overdue|completed) )?tasks(?: (?:do we have|are there))?", question
    ):
        if not ctx.can(Capability.CLIENTS_READ):
            return SearchAnswer(answer=NO_EVIDENCE)
        query = select(func.count()).select_from(Task).where(Task.studio_id == ctx.studio_id)
        label = "tasks"
        if "completed" in question:
            query = query.where(Task.done_at.is_not(None))
            label = "completed tasks"
        elif "open" in question or "overdue" in question:
            query = query.where(Task.done_at.is_(None))
            label = "open tasks"
            if "overdue" in question:
                query = query.where(Task.due_at < func.now())
                label = "overdue tasks"
        count = await db.scalar(query)
        return SearchAnswer(
            answer=f"Your studio has **{count}** {label}.",
            sources=[SearchSource(title="Tasks", href="/tasks")],
        )

    if re.fullmatch(r"how many (?:(?:new|converted) )?leads(?: (?:do we have|are there))?", question):
        if not ctx.can(Capability.CLIENTS_READ):
            return SearchAnswer(answer=NO_EVIDENCE)
        query = select(func.count()).select_from(Lead).where(Lead.studio_id == ctx.studio_id)
        label = "leads"
        if "converted" in question:
            query = query.where(Lead.status == "converted")
            label = "converted leads"
        elif "new" in question:
            query = query.where(Lead.status == "new")
            label = "new leads"
        count = await db.scalar(query)
        return SearchAnswer(
            answer=f"Your studio has **{count}** {label}.",
            sources=[SearchSource(title="Leads", href="/leads")],
        )

    metric = _DATE_PAIR.sub("", _RANGE.sub("", question)).strip()
    if not re.fullmatch(
        r"how many (?:confirmed )?(?:bookings|events)(?: (?:did|do) we have)?(?: (?:in|on))?", metric
    ):
        return None
    if not ctx.can(Capability.BOOKINGS_READ_ALL):
        return SearchAnswer(answer=NO_EVIDENCE)
    if not (period := date_range(question, studio_today(ctx))):
        return SearchAnswer(answer="Which event dates should I count?")
    start, end = period
    events = "events" in metric
    counted = EventFunction.id if events else EventFunction.order_id
    count = await db.scalar(
        select(func.count(func.distinct(counted)))
        .join(Order, Order.id == EventFunction.order_id)
        .where(
            EventFunction.studio_id == ctx.studio_id,
            Order.studio_id == ctx.studio_id,
            Order.status.in_((OrderStatus.CONFIRMED, OrderStatus.COMPLETED)),
            EventFunction.event_date.between(start, end),
        )
    )
    label = "events in confirmed or completed bookings" if events else "confirmed or completed bookings"
    return SearchAnswer(
        answer=f"From {start.isoformat()} through {end.isoformat()} there are **{count}** {label}.",
        sources=[SearchSource(title="Calendar", href="/calendar")],
    )


async def answer_question(
    body: ChatInput, ctx: StudioContext, db: AsyncSession, *, show_billing: bool
) -> SearchAnswer:
    # Database answers are free; only the grounded model answer below costs an AI credit.
    async with ai_credits.answering(ctx):
        return await _answer_question(body, ctx, db, show_billing=show_billing)


async def _answer_question(
    body: ChatInput, ctx: StudioContext, db: AsyncSession, *, show_billing: bool
) -> SearchAnswer:
    question = body.message.strip()
    normalized = " ".join(question.casefold().rstrip("?.!\u0964").split())
    if finance := await finance_answer(db, ctx, normalized, show_billing=show_billing):
        return finance
    if dues := await dues_answer(db, ctx, normalized, show_billing=show_billing):
        return dues
    if reply := await deterministic_reply(body, ctx, db):
        sources = []
        for keyword, title, href in (
            ("client", "Clients", "/clients"),
            ("booking", "Bookings", "/bookings"),
            ("task", "Tasks", "/tasks"),
            ("lead", "Leads", "/leads"),
        ):
            if keyword in normalized:
                sources.append(SearchSource(title=title, href=href))
                break
        return SearchAnswer(answer=reply.answer, sources=sources)
    if counts := await operation_count(db, ctx, normalized):
        return counts
    if _AGGREGATE.search(normalized):
        return SearchAnswer(
            answer=(
                "I don't have a verified calculation for that question. "
                "Try client count, monthly booking count, or a dated billing total."
            )
        )
    return await grounded_records_answer(body, ctx, db, show_billing=show_billing)


async def grounded_records_answer(
    body: ChatInput, ctx: StudioContext, db: AsyncSession, *, show_billing: bool, check_coverage: bool = False
) -> SearchAnswer:
    settings = get_settings()
    question = body.message.strip()
    rows = await retrieve(db, ctx, question, show_billing=show_billing)
    if not rows:
        return SearchAnswer(answer=NO_EVIDENCE)
    await db.commit()
    relevant: dict[str, dict[str, Any]] = {}
    requested = requested_kinds(words(question)) if check_coverage else set()
    for row in rows:
        if row["kind"] in requested:
            relevant.setdefault(row["kind"], row)
    draft_input = [
        {"source": str(index), "title": row["title"], "details": row["body"], "type": row["kind"]}
        for index, row in enumerate(rows, start=1)
    ]
    try:
        if (
            settings.assistant_backend == "off"
            or (settings.assistant_backend == "anthropic" and not settings.anthropic_api_key)
            or (settings.assistant_backend == "sarvam" and not settings.sarvam_api_key)
        ):
            raise ConflictError("Search AI is unavailable.")
        await ai_credits.spend(ctx)
        gate = runtime.inference() if settings.assistant_backend == "ollama" else nullcontext()
        async with gate, asyncio.timeout(25):
            draft = await draft_response(
                question, {"records": draft_input}, False, body.language, studio_search=True
            )
    except ConflictError, ServiceUnavailableError, TimeoutError:
        await ai_credits.refund()
        return SearchAnswer(
            answer="The AI answer is unavailable. These studio records may help.",
            sources=[
                SearchSource(title=row["title"], href=row["href"])
                for row in (list(relevant.values()) or rows[:4])
            ],
        )
    cited = [rows[index - 1] for index in draft.sources if 1 <= index <= len(rows)]
    actual = {row["kind"] for row in cited}
    if relevant and relevant.keys() - actual:
        facts = "\n".join(
            f"- {row['kind'].capitalize()}: {' '.join(row['body'].split())[:250]}"
            for row in relevant.values()
        )
        return SearchAnswer(
            answer=f"Here are the matching studio records.\n\n{facts}",
            sources=[SearchSource(title=row["title"], href=row["href"]) for row in relevant.values()],
        )
    if not cited or len(cited) != len(draft.sources):
        return SearchAnswer(answer=NO_EVIDENCE)
    selected = {(row["title"], row["href"]): None for row in cited}
    return SearchAnswer(
        answer=draft.answer, sources=[SearchSource(title=title, href=href) for title, href in selected]
    )
