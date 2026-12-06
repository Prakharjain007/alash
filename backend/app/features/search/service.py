"""Search across the app (Ctrl/Cmd+K): clients, bookings, invoices, quotations and galleries.

One studio-scoped ILIKE per kind, a few hits each. Every kind checks the capability that owns
it, so staff without billing never see invoice or quotation numbers here."""

import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.errors import UnprocessableError
from app.core.permissions import Capability
from app.features.billing.models import Invoice, Quotation
from app.features.bookings.models import EventFunction, FunctionStaff, Order, OrderEditor
from app.features.clients.models import Client
from app.features.gallery.models import Gallery
from app.features.search.schemas import SearchHit, SearchResults
from app.features.studios.dependencies import StudioContext

PER_KIND = 5
MIN_LENGTH = 2


def billing_visible(ctx: StudioContext, unlocked_until: datetime | None) -> bool:
    """Billing data shows only to billing managers, and only while the billing passcode (if the
    studio set one) is unlocked for this session. Reading this never extends the unlock."""
    if not ctx.can(Capability.BILLING_MANAGE):
        return False
    if not ctx.studio.billing_passcode_hash:
        return True
    return unlocked_until is not None and unlocked_until > datetime.now(UTC)


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _match(column: Any, pattern: str) -> ColumnElement[bool]:
    return column.ilike(pattern, escape="\\")  # type: ignore[no-any-return]


async def search(db: AsyncSession, ctx: StudioContext, q: str, *, show_billing: bool) -> SearchResults:
    text = " ".join(q.split())
    if len(text) < MIN_LENGTH:
        raise UnprocessableError(f"Type at least {MIN_LENGTH} characters.", code="query_too_short")
    await rate_limit.hit(f"search:{ctx.membership.id}", limit=120, window_seconds=60)
    pattern = _like(text)
    digits = re.sub(r"\D", "", text)
    sees_clients = ctx.can(Capability.CLIENTS_READ)
    out = SearchResults(clients=[], bookings=[], invoices=[], quotations=[], galleries=[])

    if sees_clients:
        conditions = [_match(Client.full_name, pattern), _match(Client.email, pattern)]
        if len(digits) >= 4:
            conditions.append(_match(Client.phone, _like(digits)))
        client_rows = await db.execute(
            select(Client.id, Client.full_name, Client.phone, Client.city)
            .where(Client.studio_id == ctx.studio_id, or_(*conditions))
            .order_by(Client.full_name)
            .limit(PER_KIND)
        )
        out.clients = [
            SearchHit(
                id=cid, title=name, subtitle=" · ".join(x for x in (phone, city) if x) or None, client_id=cid
            )
            for cid, name, phone, city in client_rows
        ]

    if ctx.can(Capability.BOOKINGS_READ_ALL) or ctx.can(Capability.BOOKINGS_READ_ASSIGNED):
        conditions = [
            _match(Order.title, pattern),
            _match(Order.bride_name, pattern),
            _match(Order.groom_name, pattern),
        ]
        if sees_clients:
            conditions.extend([_match(Client.full_name, pattern), _match(Client.email, pattern)])
            if len(digits) >= 4:
                conditions.append(_match(Client.phone, _like(digits)))
        number = getattr(Order, "number", None)  # booking numbers arrive in a later change
        if number is not None:
            conditions.append(_match(number, pattern))
        query = (
            select(Order.id, Order.title, Order.client_id, Client.full_name)
            .join(Client, Client.id == Order.client_id)
            .where(Order.studio_id == ctx.studio_id, or_(*conditions))
            .order_by(Order.created_at.desc())
            .limit(PER_KIND)
        )
        if not ctx.can(Capability.BOOKINGS_READ_ALL):
            query = query.where(
                Order.id.in_(
                    select(EventFunction.order_id)
                    .join(FunctionStaff, FunctionStaff.function_id == EventFunction.id)
                    .where(FunctionStaff.membership_id == ctx.membership.id)
                )
                | Order.id.in_(
                    select(OrderEditor.order_id).where(OrderEditor.membership_id == ctx.membership.id)
                )
            )
        out.bookings = [
            SearchHit(
                id=oid,
                title=title,
                subtitle=client_name if sees_clients else None,
                order_id=oid,
                client_id=client_id if sees_clients else None,
            )
            for oid, title, client_id, client_name in await db.execute(query)
        ]

    if show_billing:
        invoice_rows = await db.execute(
            select(Invoice.id, Invoice.number, Invoice.client_id, Invoice.order_id, Client.full_name)
            .join(Client, Client.id == Invoice.client_id)
            .where(
                Invoice.studio_id == ctx.studio_id,
                or_(_match(Invoice.number, pattern), _match(Client.full_name, pattern)),
            )
            .order_by(Invoice.issue_date.desc(), Invoice.created_at.desc())
            .limit(PER_KIND)
        )
        out.invoices = [
            SearchHit(id=iid, title=number, subtitle=name, client_id=cid, order_id=oid)
            for iid, number, cid, oid, name in invoice_rows
        ]
        conditions = [_match(Quotation.title, pattern), _match(Client.full_name, pattern)]
        q_number = getattr(Quotation, "number", None)
        if q_number is not None:
            conditions.append(_match(q_number, pattern))
        quote_rows = await db.execute(
            select(Quotation.id, Quotation.title, Quotation.client_id, Quotation.order_id, Client.full_name)
            .join(Client, Client.id == Quotation.client_id)
            .where(Quotation.studio_id == ctx.studio_id, or_(*conditions))
            .order_by(Quotation.created_at.desc())
            .limit(PER_KIND)
        )
        out.quotations = [
            SearchHit(id=qid, title=title, subtitle=name, client_id=cid, order_id=oid)
            for qid, title, cid, oid, name in quote_rows
        ]

    if ctx.can(Capability.MEDIA_MANAGE):
        gallery_rows = await db.execute(
            select(Gallery.id, Gallery.title, Gallery.order_id, Gallery.album_id, Order.title)
            .join(Order, Order.id == Gallery.order_id)
            .where(
                Gallery.studio_id == ctx.studio_id,
                or_(
                    _match(Gallery.title, pattern),
                    _match(Gallery.album_id, pattern),
                    _match(Order.title, pattern),
                ),
            )
            .order_by(Gallery.created_at.desc())
            .limit(PER_KIND)
        )
        out.galleries = [
            SearchHit(id=gid, title=title, subtitle=f"Album {album} · {booking}", order_id=oid)
            for gid, title, oid, album, booking in gallery_rows
        ]
    return out
