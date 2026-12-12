"""Small, capability-scoped context for the assistant. Titles are untrusted record data."""

import re
import unicodedata
from typing import Any

from sqlalchemy import ColumnElement, case, desc, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Capability
from app.features.bookings.models import EventFunction, FunctionStaff, Order, OrderEditor, OrderStatus
from app.features.clients.models import Client
from app.features.clients.service import studio_today
from app.features.crm.models import Lead, Task
from app.features.studios.dependencies import StudioContext

_MAX_TERMS = 8
_MAX_ROWS = 4
_MAX_VALUE = 140
_CATEGORIES = {
    "bookings": frozenset(
        {"booking", "bookings", "order", "orders", "shoot", "shoots", "calendar", "events"}
    ),
    "tasks": frozenset({"task", "tasks", "deadline", "deadlines", "todo", "reminder", "reminders"}),
    "clients": frozenset({"client", "clients", "customer", "customers"}),
    "leads": frozenset({"lead", "leads", "enquiry", "enquiries", "inquiry", "inquiries"}),
}
_STOP = frozenset(
    [
        "what",
        "who",
        "when",
        "where",
        "which",
        "how",
        "does",
        "do",
        "did",
        "is",
        "are",
        "was",
        "were",
        "the",
        "for",
        "about",
        "of",
        "to",
        "in",
        "on",
        "me",
        "my",
        "our",
        "this",
        "that",
        "there",
        "please",
        "can",
        "you",
        "get",
        "show",
        "tell",
        "list",
        "change",
        "update",
        "edit",
        "set",
        "have",
        "with",
        "recent",
        "open",
        "upcoming",
        "coming",
        "up",
        "today",
        "tomorrow",
        "next",
        "all",
        "name",
        "title",
        "status",
        "priority",
        "due",
        "from",
        "last",
        "info",
    ]
) | frozenset().union(*_CATEGORIES.values())


def _matches(terms: list[str], columns: tuple[Any, ...]) -> list[Any]:
    # The tokenizer excludes LIKE wildcards.
    return [or_(*(column.ilike(f"%{term}%") for column in columns)) for term in terms]


async def _records(
    db: AsyncSession,
    query: Any,
    terms: list[str],
    columns: tuple[Any, ...],
    category_requested: bool,
    fallback_order: Any,
) -> list[dict[str, str]]:
    matches = _matches(terms, columns)
    if matches:
        query = query.where(or_(*matches)).order_by(
            desc(sum((case((match, 1), else_=0) for match in matches), start=literal(0)))
        )
    elif not category_requested:
        return []
    rows = (await db.execute(query.order_by(fallback_order).limit(_MAX_ROWS))).mappings()
    return [
        {str(key): str(value)[:_MAX_VALUE] for key, value in row.items() if value is not None} for row in rows
    ]


async def build_context(
    db: AsyncSession, ctx: StudioContext, question: str, *, only: str | None = None
) -> dict[str, list[dict[str, str]]]:
    """Retrieve accessible records using bounded lexical matching over explicit fields."""
    # Vowel signs and other combining marks are part of names in Indic scripts.
    searchable = "".join(
        char if char.isalnum() or char == "-" or unicodedata.category(char).startswith("M") else " "
        for char in question[:1200].lower()
    )
    words = re.findall(r"[^ -]+(?:-[^ -]+)*", searchable)
    terms = list(dict.fromkeys(word for word in words if 2 <= len(word) <= 64 and word not in _STOP))[
        :_MAX_TERMS
    ]
    requested = {key for key, keywords in _CATEGORIES.items() if keywords.intersection(words)}
    result: dict[str, list[dict[str, str]]] = {}
    all_bookings = ctx.can(Capability.BOOKINGS_READ_ALL)
    if only in (None, "bookings") and (all_bookings or ctx.can(Capability.BOOKINGS_READ_ASSIGNED)):
        # Every booking carries its next event date so answers about "when" stay grounded.
        next_date = (
            select(func.min(EventFunction.event_date))
            .where(
                EventFunction.studio_id == ctx.studio_id,
                EventFunction.order_id == Order.id,
                EventFunction.event_date >= studio_today(ctx),
            )
            .correlate(Order)
            .scalar_subquery()
        )
        query = select(Order.id, Order.title, Order.number, Order.status, next_date.label("next_date")).where(
            Order.studio_id == ctx.studio_id
        )
        fallback: ColumnElement[Any] = Order.created_at.desc()
        if all_bookings and {"upcoming", "coming", "next"}.intersection(words):
            query = query.where(Order.status == OrderStatus.CONFIRMED, next_date.is_not(None))
            fallback = next_date.asc()
        if not all_bookings:
            shoots = (
                select(EventFunction.order_id)
                .join(FunctionStaff, FunctionStaff.function_id == EventFunction.id)
                .where(
                    EventFunction.studio_id == ctx.studio_id,
                    FunctionStaff.studio_id == ctx.studio_id,
                    FunctionStaff.membership_id == ctx.membership.id,
                )
            )
            edits = select(OrderEditor.order_id).where(
                OrderEditor.studio_id == ctx.studio_id, OrderEditor.membership_id == ctx.membership.id
            )
            query = query.where(Order.id.in_(shoots) | Order.id.in_(edits))
        result["bookings"] = await _records(
            db, query, terms, (Order.title, Order.number), "bookings" in requested, fallback
        )

    if ctx.can(Capability.CLIENTS_READ):
        tasks = select(
            Task.id,
            Task.title,
            Task.priority,
            Task.due_at,
            case((Task.done_at.is_not(None), "done"), else_="open").label("status"),
        ).where(Task.studio_id == ctx.studio_id)
        if "open" in words:
            tasks = tasks.where(Task.done_at.is_(None))
        clients = select(Client.id, Client.full_name.label("title"), Client.city, Client.company).where(
            Client.studio_id == ctx.studio_id
        )
        leads = select(Lead.id, Lead.name.label("title"), Lead.event_date, Lead.status).where(
            Lead.studio_id == ctx.studio_id
        )
        if only in (None, "tasks"):
            result["tasks"] = await _records(
                db, tasks, terms, (Task.title,), "tasks" in requested, Task.due_at.asc().nulls_last()
            )
        if only in (None, "clients"):
            result["clients"] = await _records(
                db, clients, terms, (Client.full_name,), "clients" in requested, Client.full_name.asc()
            )
        if only in (None, "leads"):
            result["leads"] = await _records(
                db, leads, terms, (Lead.name,), "leads" in requested, Lead.created_at.desc()
            )
    return {key: rows for key, rows in result.items() if rows}
