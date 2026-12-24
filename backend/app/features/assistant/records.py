"""Read-only tools for a selected studio record."""

import asyncio
from contextlib import nullcontext
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError
from app.core.permissions import Capability
from app.core.region import format_money
from app.features.assistant import runtime
from app.features.assistant.provider import draft_response
from app.features.assistant.schemas import AssistantRecord, ChatInput, ChatLink, ChatResponse
from app.features.auth.models import AuthSession
from app.features.billing import service as billing
from app.features.bookings import deliverables
from app.features.bookings import service as bookings
from app.features.bookings.models import Order
from app.features.clients import service as clients
from app.features.studios.dependencies import StudioContext


@dataclass(frozen=True)
class RecordFacts:
    title: str
    href: str
    details: tuple[str, ...]
    private: bool = False


async def record_facts(
    db: AsyncSession, ctx: StudioContext, session: AuthSession, record: AssistantRecord
) -> RecordFacts:
    if record.kind == "booking":
        booking = await bookings.get_order(db, ctx, record.id)
        facts = [f"Status: {booking.status.value.replace('_', ' ')}"]
        for function in booking.functions[:8]:
            facts.append(f"Event: {function.name}, {function.event_date or 'date to be decided'}")
        pending = await deliverables.list_for_order(db, ctx, record.id)
        for item in [item for item in pending if item.status != "delivered"][:8]:
            due = f", due {item.due_on}" if item.due_on else ""
            facts.append(f"Pending delivery: {item.name}, {item.status}{due}")
        return RecordFacts(f"{booking.number} · {booking.title}", f"/bookings/{record.id}", tuple(facts))
    if record.kind == "client":
        client = await clients.get_client(db, ctx, record.id)
        facts = []
        if client.city:
            facts.append(f"City: {client.city}")
        if ctx.can(Capability.BOOKINGS_READ_ALL):
            count = await db.scalar(
                select(func.count(Order.id)).where(
                    Order.studio_id == ctx.studio_id, Order.client_id == client.id
                )
            )
            facts.append(f"Booking records: {count or 0}")
        return RecordFacts(client.full_name, f"/clients/{record.id}", tuple(facts))

    billing.require_read(ctx)
    await billing.ensure_unlocked(db, ctx, session)
    invoice = await billing.get_invoice(db, ctx, record.id)

    def money(amount: int) -> str:
        return format_money(amount, ctx.studio.country)

    facts = [
        f"Payment status: {invoice.payment_state}",
        f"Total: {money(invoice.total_paise)}",
        f"Received: {money(invoice.paid_paise)}",
    ]
    if invoice.payment_state != "cancelled":
        facts.append(f"Outstanding: {money(max(0, invoice.total_paise - invoice.paid_paise))}")
    if invoice.due_date is not None:
        facts.append(f"Due: {invoice.due_date.isoformat()}")
    return RecordFacts(
        f"Invoice {invoice.number}", f"/billing/invoices/{record.id}", tuple(facts), private=True
    )


def snapshot(record: RecordFacts) -> str:
    # Escape record-supplied Markdown and render only the fields selected by this tool.
    def plain(text: str) -> str:
        return " ".join(text.split()).translate({ord(char): f"\\{char}" for char in "*_`[]~<>|\\"})

    header = f"**{plain(record.title)}**"
    if not record.details:
        return f"{header}\n\nNo summary details are on file."
    return header + "\n\n" + "\n".join(f"- {plain(detail)}" for detail in record.details)


async def answer_record(
    body: ChatInput, ctx: StudioContext, db: AsyncSession, session: AuthSession
) -> ChatResponse:
    assert body.record is not None
    facts = await record_facts(db, ctx, session, body.record)
    result = ChatResponse(answer=snapshot(facts), links=[ChatLink(label=facts.title, url=facts.href)])
    result._keep_in_history = not facts.private
    normalized = " ".join(body.message.casefold().rstrip(".?!").split())
    if normalized == f"summarize this {body.record.kind}" or not facts.details:
        return result

    settings = get_settings()
    backend = settings.assistant_backend
    if (
        backend == "off"
        or (backend == "anthropic" and not settings.anthropic_api_key)
        or (backend == "sarvam" and not settings.sarvam_api_key)
    ):
        return result

    from app.features.subscriptions import ai_credits

    await ai_credits.spend(ctx)  # only this model call costs a credit; the facts above are free
    await db.commit()
    timing = runtime.current_timing.get()
    if timing:
        timing.route = "analysis"
    gate = runtime.inference() if backend == "ollama" else nullcontext()
    try:
        async with gate, asyncio.timeout(12):
            draft = await draft_response(
                body.message,
                {"records": [{"source": "1", "title": facts.title, "details": " | ".join(facts.details)}]},
                False,
                body.language,
                studio_search=True,
            )
    except ServiceUnavailableError, TimeoutError:
        await ai_credits.refund()
        return result
    if draft.sources == [1]:
        result.answer = draft.answer
    return result
