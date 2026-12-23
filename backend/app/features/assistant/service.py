"""Assistant orchestration and permission-checked mutations."""

import json
import re
import uuid
from datetime import date, timedelta
from typing import Any, cast
from urllib.parse import quote

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.core.region import format_money
from app.features.assistant import guardrails, knowledge, lifecycle, runtime
from app.features.assistant.context import build_context
from app.features.assistant.models import AssistantExchange
from app.features.assistant.provider import (
    EARLIER_TURNS,
    HISTORY_TURNS,
    AnswerSink,
    draft_response,
    earlier_summary,
    extract_intent,
    read_payment_image,
)
from app.features.assistant.schemas import (
    AddPaymentPlan,
    ApplyInput,
    AssignCrew,
    BlockDate,
    BookingCrewRevision,
    Change,
    ChatInput,
    ChatLink,
    ChatResponse,
    Creation,
    Draft,
    Edit,
    InviteMember,
    Language,
    NewBooking,
    NewClient,
    NewLead,
    NewPackage,
    NewService,
    NewTask,
    Proposal,
    ProposalChoice,
    RecordExpense,
    RecordPayment,
    ShareByWhatsApp,
    UpdateCataloguePrice,
    UpdateDelivery,
)
from app.features.audit import service as audit
from app.features.audit.models import AuditLog
from app.features.auth.models import AuthSession
from app.features.billing import documents, plan
from app.features.billing import schemas as billing_schemas
from app.features.billing import service as billing
from app.features.billing.images import screenshot_bytes as proof_bytes
from app.features.billing.models import (
    Invoice,
    InvoiceStatus,
    Payment,
    PaymentPlanItem,
    Quotation,
    ShareDocument,
)
from app.features.bookings import capacity, deliverables
from app.features.bookings import schemas as booking_schemas
from app.features.bookings import service as bookings
from app.features.bookings.models import EventFunction, FunctionCrew, Order, OrderStatus
from app.features.clients import schemas
from app.features.clients import service as clients
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.crm import service as crm
from app.features.crm.models import Lead
from app.features.packages import schemas as catalogue_schemas
from app.features.packages import service as catalogue
from app.features.packages.models import StudioPackage, StudioService
from app.features.studios.dependencies import StudioContext
from app.features.team import service as team

CREATE = TypeAdapter(Creation)


def creation_name(create: Creation) -> str:
    if isinstance(create, NewService):
        return "service"
    return create.kind


def booking_billing(create: NewBooking) -> bool:
    return bool(create.payment_plan or create.prepare_quotation)


def require_creation_access(create: Creation, ctx: StudioContext) -> None:
    if isinstance(create, NewBooking):
        ctx.require(Capability.BOOKINGS_WRITE)
        ctx.require(Capability.CLIENTS_READ)
        if create.crew_names or create.crew_revisions:
            ctx.require(Capability.CREW_READ)
        if booking_billing(create):
            ctx.require(Capability.BILLING_MANAGE)
    elif isinstance(create, (RecordPayment, RecordExpense, ShareByWhatsApp, AddPaymentPlan)):
        ctx.require(Capability.BILLING_MANAGE)
    elif isinstance(create, InviteMember):
        ctx.require(Capability.TEAM_MANAGE)
    elif isinstance(create, (BlockDate, AssignCrew, UpdateDelivery)):
        ctx.require(Capability.BOOKINGS_WRITE)
    elif isinstance(create, (NewPackage, NewService, UpdateCataloguePrice)):
        ctx.require(Capability.STUDIO_MANAGE)
    else:
        ctx.require(Capability.CLIENTS_READ)
        ctx.require(Capability.CLIENTS_WRITE)


# Common English lookups share the model's permission-scoped retrieval.
QUICK_LOOKUPS = {
    "upcoming bookings": (
        Capability.BOOKINGS_READ_ALL,
        "upcoming bookings",
        "bookings",
        "Upcoming confirmed bookings",
        (("title", "Booking"), ("next_date", "Next date")),
    ),
    "open tasks": (
        Capability.CLIENTS_READ,
        "open tasks",
        "tasks",
        "Open tasks",
        (("title", "Task"), ("priority", "Priority")),
    ),
    "recent leads": (
        Capability.CLIENTS_READ,
        "recent leads",
        "leads",
        "Recent leads",
        (("title", "Lead"), ("event_date", "Event date"), ("status", "Status")),
    ),
}
LOOKUP_ALIASES = {
    "what bookings are coming up": "upcoming bookings",
    "what are my upcoming bookings": "upcoming bookings",
    "show me upcoming bookings": "upcoming bookings",
    "list upcoming bookings": "upcoming bookings",
    "show upcoming confirmed bookings": "upcoming bookings",
    "which studio tasks are still open": "open tasks",
    "which tasks are open": "open tasks",
    "show me open tasks": "open tasks",
    "which tasks are still open": "open tasks",
    "list open tasks": "open tasks",
    "show me recent leads": "recent leads",
    "show recent leads": "recent leads",
    "list recent leads": "recent leads",
}
SIMPLE_CLIENT = re.compile(
    r"(?i:add a client named) ([A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*(?: [A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*){0,2})"
)
SIMPLE_TASK = re.compile(r"(?:create|add) a task (?:to|called|named) ([^\n]{1,200})", re.I)
CLIENT_COUNT = {
    # Typos ("cleints") and dropped words ("how many clients i have") still count.
    "en": re.compile(
        r"(?:how many|total|number of) (?:clients?|cleints?|clints?|clinets?|cliens?)"
        r"(?: (?:do |have |did )?(?:i|we)(?: have| got)?| are there| in (?:my|our|the) studio)?"
        r"|(?:total )?client count"
    ),
    "hi": re.compile(
        r"(?:मेरे |हमारे )?कितने (?:क्लाइंट्स?|क्लायंट्स?|ग्राहक) हैं"
        r"(?:[, ]+(?:मुझे |मेरे को )?(?:नंबर |संख्या )?बताओ)?"
    ),
    "hinglish": re.compile(r"(?:(?:mere|hamare) )?kitne clients? (?:hain|hai)"),
}
CLIENT_COUNT_REPLY = {
    "en": "Your studio has **{count}** client records.",
    "hi": "आपके स्टूडियो में **{count}** क्लाइंट हैं।",
    "hinglish": "Aapke studio mein **{count}** clients hain.",
}
MONTHLY_BOOKINGS = {
    "en": re.compile(
        r"how many (?:confirmed )?bookings (?:(?:did|do) (?:i|we) have |(?:were|are) there )?"
        r"(?:in )?(this|last) month"
    ),
    "hi": re.compile(
        r"(?:(?:मेरे|हमारे) )?(इस|पिछले) महीने (?:में )?कितन[ेीा] (?:कन्फर्म )?"
        r"बुकिंग(?:्स)? (?:थ[ीेा][ंँ]?|है[ंँ]?)"
    ),
    "hinglish": re.compile(
        r"(?:mere|hamare)?\s*(is|pichhle|pichle) mahine (?:mein |me )?kitni bookings? (?:thi|thin|hain|hui)"
    ),
}
INTENT_READS = {
    "client_count": "How many clients do I have?",
    "bookings_this_month": "How many bookings this month?",
    "bookings_last_month": "How many bookings last month?",
    "upcoming": "Upcoming bookings",
    "tasks": "List open tasks",
    "leads": "Recent leads",
    "deliveries": "Show pending deliverables",
    "overdue": "Show overdue balances",
}
READ_ALIASES: dict[str, tuple[str, Language]] = {
    "आने वाली बुकिंग दिखाओ": (INTENT_READS["upcoming"], "hi"),
    "मेरी अगली बुकिंग दिखाओ": (INTENT_READS["upcoming"], "hi"),
    "बाकी काम दिखाओ": (INTENT_READS["tasks"], "hi"),
    "नई लीड दिखाओ": (INTENT_READS["leads"], "hi"),
    "कौन सी डिलीवरी बाकी हैं": (INTENT_READS["deliveries"], "hi"),
    "बकाया भुगतान दिखाओ": (INTENT_READS["overdue"], "hi"),
    "aane wali bookings dikhao": (INTENT_READS["upcoming"], "hinglish"),
    "pending kaam dikhao": (INTENT_READS["tasks"], "hinglish"),
    "nayi leads dikhao": (INTENT_READS["leads"], "hinglish"),
    "kaunsi deliveries baki hain": (INTENT_READS["deliveries"], "hinglish"),
    "baki payments dikhao": (INTENT_READS["overdue"], "hinglish"),
    "any deliveries still outstanding": (INTENT_READS["deliveries"], "en"),
    "what invoices are past due": (INTENT_READS["overdue"], "en"),
}
UNSUPPORTED_REPLY = {
    "en": "I couldn't match that to a Slate action. Try naming one client, booking, task, or date.",
    "hi": "मैं यह अनुरोध Slate में पहचान नहीं पाया। एक क्लाइंट, बुकिंग, काम या तारीख का नाम बताइए।",
    "hinglish": "Yeh request Slate mein match nahi hui. Ek client, booking, task ya date batayein.",
}


def request_language(body: ChatInput) -> Language:
    if body.language != "auto":
        return body.language
    if re.search(r"[\u0900-\u097f]", body.message):
        return "hi"
    if re.search(r"\b(?:kitn[ei]|dikhao|hamare|mahine|kaunsi|baki|baaki|hai|hain)\b", body.message, re.I):
        return "hinglish"
    return "en"


CLIENT_LOOKUP = re.compile(r"(?:find|show(?: me)?) (?:the )?client (.+)")
CLIENT_CITY = re.compile(r"(?:what|which) city (?:is|does) (.+?) (?:in|live in)")
CLIENT_CITY_HI = re.compile(r"(.+?) (?:किस शहर में (?:है|हैं|रहते हैं|रहती हैं)|का शहर क्या है)")
CLIENT_FIELD_CHANGE = re.compile(r"change ([^\n]{1,120}?)[\u2019']s (city|company) to ([^\n]{1,160})", re.I)
CATALOGUE_PRICE = re.compile(r"set the (service|package) ([^\n]{1,120}) price to ₹\s*([0-9]{1,8})", re.I)
MARKDOWN_CELL = str.maketrans({char: f"&#{ord(char)};" for char in "&|\\`*_~<>[]!"})


HINDI_TABLE_LABELS = {
    "Matching clients": "मिलते हुए क्लाइंट",
    "Upcoming confirmed bookings": "आने वाली पक्की बुकिंग",
    "Open tasks": "बाकी काम",
    "Recent leads": "हाल की लीड",
    "Pending deliveries (up to 10)": "बाकी डिलीवरी (अधिकतम 10)",
    "Overdue invoices (up to 10)": "समय से बकाया इनवॉइस (अधिकतम 10)",
    "Client": "क्लाइंट",
    "City": "शहर",
    "Company": "कंपनी",
    "Booking": "बुकिंग",
    "Next date": "अगली तारीख",
    "Task": "काम",
    "Priority": "प्राथमिकता",
    "Lead": "लीड",
    "Event date": "इवेंट की तारीख",
    "Status": "स्थिति",
    "Deliverable": "डिलीवरी",
    "Due": "अंतिम तारीख",
    "Invoice": "इनवॉइस",
    "Outstanding": "बकाया",
}


def lookup_table(
    title: str, columns: tuple[tuple[str, str], ...], rows: list[dict[str, str]], *, language: Language = "en"
) -> str:
    if language == "hi":
        title = HINDI_TABLE_LABELS.get(title, title)
        columns = tuple((key, HINDI_TABLE_LABELS.get(label, label)) for key, label in columns)
    if not rows:
        empty = {"hi": "कोई मिलते हुए रिकॉर्ड नहीं मिले।", "hinglish": "Koi matching records nahi mile."}
        return f"**{title}**\n\n{empty.get(language, 'No matching records found.')}"
    header = "| " + " | ".join(label for _, label in columns) + " |"
    divider = "| " + " | ".join("---" for _ in columns) + " |"
    lines = [f"**{title}**", "", header, divider]
    for row in rows:
        values = [" ".join(row.get(key, "").split()).translate(MARKDOWN_CELL) or "—" for key, _ in columns]
        lines.append("| " + " | ".join(values) + " |")
    if len(rows) == 4:
        lines.extend(("", "पहले 4 रिकॉर्ड दिखा रहे हैं।" if language == "hi" else "Showing the first 4 matches."))
    return "\n".join(lines)


def secret() -> str:
    return get_settings().secret_key.get_secret_value()


def validated_edit(edit: Edit) -> schemas.ClientUpdate:
    try:
        return schemas.ClientUpdate.model_validate({edit.field: edit.value})
    except ValidationError:
        raise ConflictError("The proposed value is invalid.", code="assistant_invalid_value") from None


def creation_proposal(
    ctx: StudioContext,
    create: Creation,
    summary: str,
    changes: list[Change],
    *,
    proposal_id: uuid.UUID | None = None,
    order_revision: tuple[uuid.UUID, str] | None = None,
) -> Proposal:
    token = security.sign_payload(
        secret(),
        {
            "kind": "assistant.create",
            "studio": str(ctx.studio_id),
            "user": str(ctx.user.id),
            "proposal_id": str(proposal_id or uuid.uuid4()),
            "tracked": True,
            "create": create.model_dump(mode="json"),
            "order_revision": (str(order_revision[0]), order_revision[1]) if order_revision else None,
        },
        ttl_seconds=300,
    )
    if len(token) > 8192:
        raise UnprocessableError("This proposal is too large. Ask for a smaller change.")
    return Proposal(token=token, summary=summary, changes=changes)


async def catalogue_price_target(
    db: AsyncSession, ctx: StudioContext, change: UpdateCataloguePrice, *, lock: bool = False
) -> StudioPackage | StudioService:
    model = StudioPackage if change.item == "package" else StudioService
    query = select(model).where(
        model.studio_id == ctx.studio_id,
        model.archived.is_(False),
        model.id == change.target_id
        if lock and change.target_id
        else func.lower(model.name) == change.name.lower(),
    )
    rows = (await db.scalars((query.with_for_update() if lock else query).limit(2))).all()
    if len(rows) > 1:
        raise ConflictError("Several catalogue items match. Use the settings page to choose the exact item.")
    if not rows:
        raise NotFoundError("I could not find that active catalogue item. Use its exact name.")
    return cast(StudioPackage | StudioService, rows[0])


async def crew_targets(
    db: AsyncSession, ctx: StudioContext, create: AssignCrew, *, lock: bool = False
) -> tuple[EventFunction, CrewMember]:
    functions = (
        select(EventFunction)
        .where(
            EventFunction.studio_id == ctx.studio_id,
            EventFunction.order_id == create.order_id,
            EventFunction.id == create.function_id
            if lock and create.function_id
            else func.lower(EventFunction.name) == create.function_name.lower(),
        )
        .limit(2)
    )
    members = (
        select(CrewMember)
        .where(
            CrewMember.studio_id == ctx.studio_id,
            CrewMember.is_active.is_(True),
            CrewMember.id == create.crew_id
            if lock and create.crew_id
            else func.lower(CrewMember.name) == create.crew_name.lower(),
        )
        .limit(2)
    )
    matched_functions = (await db.scalars(functions.with_for_update() if lock else functions)).all()
    matched_members = (await db.scalars(members.with_for_update() if lock else members)).all()
    if len(matched_functions) != 1 or len(matched_members) != 1:
        raise ConflictError("I could not identify one function and one active crew member. Check the names.")
    return matched_functions[0], matched_members[0]


async def booking_warnings(db: AsyncSession, ctx: StudioContext, day: date) -> str:
    check = booking_schemas.AvailabilityCheck(functions=[booking_schemas.AvailabilityItem(event_date=day)])
    clashes = await bookings.check_availability(db, ctx, check)
    days = await capacity.day_warnings(db, ctx, [day])
    if clashes or days:
        return (
            f"Calendar check for **{day}** found **{len(clashes)}** existing events "
            f"and **{len(days)}** capacity warnings."
        )
    return f"No booking or capacity conflicts found for **{day}**."


OVERDUE_QUESTIONS = {"show overdue balances", "who owes me money", "overdue invoices"}

WORKSPACE_PAGES = {
    "dashboard": "/dashboard",
    "leads": "/leads",
    "clients": "/clients",
    "bookings": "/bookings",
    "calendar": "/calendar",
    "tasks": "/tasks",
    "crew": "/crew",
    "team": "/team",
    "billing": "/billing",
    "quotes": "/billing/quotations",
    "payments": "/billing/payments",
    "expenses": "/billing/expenses",
    "packages": "/settings/packages",
    "services": "/settings/services",
    "deliverables": "/deliverables",
    "shares": "/shares",
    "settings": "/settings",
}


async def deterministic_reply(body: ChatInput, ctx: StudioContext, db: AsyncSession) -> ChatResponse | None:
    message = body.message.strip()
    if not message:
        return ChatResponse(answer="Enter a question or describe the change you want.")
    normalized = " ".join(message.casefold().rstrip(".?!।").split())
    if ctx.can(Capability.CLIENTS_READ) and body.language in ("auto", "en", "hi", "hinglish"):
        for source, pattern in CLIENT_COUNT.items():
            if pattern.fullmatch(normalized):
                count = await db.scalar(
                    select(func.count()).select_from(Client).where(Client.studio_id == ctx.studio_id)
                )
                reply_language = source if body.language == "auto" else body.language
                return ChatResponse(answer=CLIENT_COUNT_REPLY[reply_language].format(count=count))
    if ctx.can(Capability.BOOKINGS_READ_ALL) and body.language in ("auto", "en", "hi", "hinglish"):
        for source, pattern in MONTHLY_BOOKINGS.items():
            if period := pattern.fullmatch(normalized):
                current_month = clients.studio_today(ctx).replace(day=1)
                previous = period[1] in ("last", "पिछले", "pichhle", "pichle")
                start = (current_month - timedelta(days=1)).replace(day=1) if previous else current_month
                end = (start + timedelta(days=32)).replace(day=1)
                count = await db.scalar(
                    select(func.count(func.distinct(EventFunction.order_id)))
                    .join(Order, Order.id == EventFunction.order_id)
                    .where(
                        EventFunction.studio_id == ctx.studio_id,
                        Order.studio_id == ctx.studio_id,
                        Order.status.in_((OrderStatus.CONFIRMED, OrderStatus.COMPLETED)),
                        EventFunction.event_date >= start,
                        EventFunction.event_date < end,
                    )
                )
                reply_language = source if body.language == "auto" else body.language
                if reply_language == "hi":
                    month = "पिछले महीने" if previous else "इस महीने"
                    answer = f"{month} के लिए **{count}** पक्की बुकिंग दर्ज हैं।"
                elif reply_language == "hinglish":
                    month = "Pichhle mahine" if previous else "Is mahine"
                    answer = f"{month} ke liye **{count}** confirmed bookings hain."
                else:
                    month = "Last month" if previous else "This month"
                    answer = f"{month} has **{count}** confirmed or completed bookings by event date."
                return ChatResponse(answer=answer)
    lookup = QUICK_LOOKUPS.get(LOOKUP_ALIASES.get(normalized, normalized))
    if lookup and ctx.can(lookup[0]):
        _, query, category, title, columns = lookup
        records = await build_context(db, ctx, query, only=category)
        return ChatResponse(
            answer=lookup_table(title, columns, records.get(category, []), language=request_language(body))
        )

    client_lookup = (
        CLIENT_LOOKUP.fullmatch(normalized)
        or CLIENT_CITY.fullmatch(normalized)
        or CLIENT_CITY_HI.fullmatch(normalized)
    )
    if client_lookup and ctx.can(Capability.CLIENTS_READ):
        name = client_lookup[1]
        # Compare the full name before limiting. Common surnames can fill lexical search's top four.
        rows = await db.execute(
            select(Client.full_name, Client.city, Client.company)
            .where(Client.studio_id == ctx.studio_id, func.lower(Client.full_name) == name.lower())
            .order_by(Client.id)
            .limit(4)
        )
        return ChatResponse(
            answer=lookup_table(
                "Matching clients",
                (("title", "Client"), ("city", "City"), ("company", "Company")),
                [
                    {"title": title, "city": city or "", "company": company or ""}
                    for title, city, company in rows
                ],
                language=request_language(body),
            )
        )

    return None


async def recent_turns(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    limit: int = HISTORY_TURNS,
    offset: int = 0,
    thread_id: uuid.UUID | None = None,
) -> list[tuple[str, str]]:
    """This member's latest exchanges in this studio, oldest first (`offset` skips the newest).

    Keyed by membership (one per person per studio) and the membership's access version, exactly
    like the history panel, so nothing from another studio or from before a role change is sent.
    """
    rows = await db.execute(
        select(AssistantExchange.question, AssistantExchange.answer)
        .where(*lifecycle.scope(ctx, thread_id))
        .order_by(AssistantExchange.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [
        (lifecycle.redact(question), lifecycle.redact(answer)) for question, answer in reversed(rows.all())
    ]


def remember(db: AsyncSession, ctx: StudioContext, body: ChatInput, result: ChatResponse) -> bool:
    """Keep allowed turns for this member, excluding passcode-protected billing lookups."""
    message = body.message.strip()
    if not message or not result._keep_in_history or guardrails.refusal(message, body.language):
        return False
    row = AssistantExchange(
        id=uuid.uuid7(),
        membership_id=ctx.membership.id,
        access_updated_at=ctx.membership.updated_at,
        thread_id=body.thread_id,
        request_id=body.request_id,
        question=lifecycle.redact(body.message),
        answer=lifecycle.redact(result.answer),
        links=[
            {"label": lifecycle.redact(link.label), "url": link.url}
            for link in result.links
            if re.fullmatch(r"/(?!/)[A-Za-z0-9/_#?=&.%-]*", link.url)
        ][:12],
        route=result.route,
    )
    db.add(row)
    result.exchange_id = row.id
    lifecycle.remember_actions(db, row, result)
    return True


async def direct_read(
    body: ChatInput, ctx: StudioContext, db: AsyncSession, session: AuthSession
) -> ChatResponse | None:
    message = body.message.strip()
    normalized = " ".join(message.casefold().rstrip(".?!।").split())
    alias = READ_ALIASES.get(normalized)
    if alias:
        command, language = alias
        body = body.model_copy(
            update={"message": command, "language": language if body.language == "auto" else body.language}
        )
        message = body.message
    page = message.casefold().removeprefix("open ").rstrip(".")
    if message.casefold().startswith("open ") and page in WORKSPACE_PAGES:
        return ChatResponse(
            answer=f"Open {page} in Slate.", links=[ChatLink(label=f"Open {page}", url=WORKSPACE_PAGES[page])]
        )
    if message.casefold().rstrip("?.") in {"what is left to deliver", "show pending deliverables"}:
        rows = await deliverables.board(db, ctx, limit=10)
        return ChatResponse(
            answer=lookup_table(
                "Pending deliveries (up to 10)",
                (("booking", "Booking"), ("item", "Deliverable"), ("status", "Status"), ("due", "Due")),
                [
                    {
                        "booking": row.order_number,
                        "item": row.name,
                        "status": deliverables.STATUS_LABEL[row.status],
                        "due": str(row.due_on) if row.due_on else "",
                    }
                    for row in rows
                ],
                language=request_language(body),
            ),
            links=[
                ChatLink(label=f"Open {number}", url=f"/bookings/{order_id}")
                for order_id, number in {row.order_id: row.order_number for row in rows}.items()
            ],
        )
    availability = re.fullmatch(
        r"(?:check availability(?: on)?|is) (\d{4}-\d{2}-\d{2})(?: free)?[?.]?", message.casefold()
    )
    if availability:
        try:
            day = date.fromisoformat(availability[1])
        except ValueError:
            return ChatResponse(answer="Enter a valid date in YYYY-MM-DD format.")
        return ChatResponse(answer=await booking_warnings(db, ctx, day))
    if message.casefold().rstrip("?.") in OVERDUE_QUESTIONS:
        billing.require_read(ctx)
        await billing.ensure_unlocked(db, ctx, session)
        paid = (
            select(func.coalesce(func.sum(Payment.amount_paise), 0))
            .where(Payment.invoice_id == Invoice.id, Payment.voided_at.is_(None))
            .correlate(Invoice)
            .scalar_subquery()
        )
        balance = (billing.net_total() - paid).label("balance")
        overdue_rows = (
            await db.execute(
                select(Invoice.number, Invoice.due_date, Client.full_name, balance)
                .join(Client, Client.id == Invoice.client_id)
                .where(
                    Invoice.studio_id == ctx.studio_id,
                    Invoice.status == InvoiceStatus.ISSUED,
                    Invoice.due_date < clients.studio_today(ctx),
                    balance > 0,
                )
                .order_by(Invoice.due_date, Invoice.id)
                .limit(10)
            )
        ).all()
        result = ChatResponse(
            suggestions=[f"Remind invoice {row.number}" for row in overdue_rows]
            if ctx.can(Capability.BILLING_MANAGE)
            else [],
            answer=lookup_table(
                "Overdue invoices (up to 10)",
                (("number", "Invoice"), ("client", "Client"), ("due", "Due"), ("balance", "Outstanding")),
                [
                    {
                        "number": number,
                        "client": name,
                        "due": str(due),
                        "balance": format_money(amount, ctx.studio.country),
                    }
                    for number, due, name, amount in overdue_rows
                ],
                language=request_language(body),
            ),
        )
        result._keep_in_history = False
        return result
    return await deterministic_reply(body, ctx, db)


READ_DOMAINS = (
    re.compile(r"\b(?:clients?|customers?)\b|क्लाइंट|ग्राहक", re.I),
    re.compile(r"\b(?:bookings?|events?|shoots?)\b|बुकिंग", re.I),
    re.compile(r"\b(?:tasks?|deliver(?:ies|ables))\b|काम|डिलीवरी", re.I),
    re.compile(r"\b(?:leads?|enquir(?:y|ies))\b|लीड", re.I),
    re.compile(r"\b(?:payments?|invoices?|balances?|billing|quotes?)\b|भुगतान|बकाया", re.I),
    re.compile(r"\b(?:galleries|gallery|crew|staff)\b|गैलरी|टीम", re.I),
)


def analysis_question(message: str) -> bool:
    read = re.match(
        r"(?:please )?(?:summari[sz]e|compare|show|give|review|what|which|how|tell)\b", message, re.I
    )
    write = re.search(
        r"\b(?:create|delete|assign|cancel|update|change|record|send|mark|apply)\b", message, re.I
    )
    return bool(
        read and not write and sum(pattern.search(message) is not None for pattern in READ_DOMAINS) >= 2
    )


async def grounded_reply(
    body: ChatInput, ctx: StudioContext, db: AsyncSession, session: AuthSession
) -> ChatResponse:
    from app.features.search.answers import grounded_records_answer
    from app.features.search.service import billing_visible

    timing = runtime.current_timing.get()
    if timing:
        timing.route = "analysis"

    wants_billing = bool(
        re.search(
            r"\b(?:payments?|billing|balances?|invoice[s]?|quotations?|quotes?|revenue|overdue|outstanding)\b"
            r"|भुगतान|बकाया|इनवॉइस",
            body.message,
            re.I,
        )
    )
    show_billing = wants_billing and billing_visible(ctx, session.billing_unlocked_until)
    analysis = await grounded_records_answer(body, ctx, db, show_billing=show_billing, check_coverage=True)
    result = ChatResponse(
        answer=analysis.answer,
        links=[ChatLink(label=source.title, url=source.href) for source in analysis.sources],
    )
    result._keep_in_history = not show_billing
    return result


METHOD_WORDS = {
    "cash": "cash",
    "upi": "UPI",
    "bank_transfer": "bank transfer",
    "card": "card",
    "cheque": "cheque",
    "other": "other",
}


async def with_image_facts(body: ChatInput, ctx: StudioContext) -> ChatInput:
    """Turns an attached payment screenshot into words the usual chat flow understands, then drops the
    image. Only people who can record payments may send one."""
    if not body.image:
        return body
    billing.require_manage(ctx)
    jpeg = proof_bytes(body.image)
    assert jpeg is not None
    facts = await read_payment_image(jpeg)
    if not facts.is_payment:
        raise UnprocessableError(
            "That image doesn't look like a payment. Attach a UPI screen, bank slip or cheque photo.",
            code="assistant_not_payment",
        )
    seen = [
        f"amount ₹{facts.amount_rupees:g}" if facts.amount_rupees else None,
        f"paid on {facts.paid_on.isoformat()}" if facts.paid_on else None,
        f"by {METHOD_WORDS[facts.method]}" if facts.method else None,
        f"reference {facts.reference[:60]}" if facts.reference else None,
        f"from {facts.payer_name[:60]}" if facts.payer_name else None,
    ]
    note = "; ".join(part for part in seen if part)
    text = body.message.strip()
    note = note or "no readable details"
    message = f"{text}\n(Record this payment. The attached payment screenshot shows: {note}.)"
    return body.model_copy(update={"message": message[:2000], "image": None})


async def chat(
    body: ChatInput,
    ctx: StudioContext,
    db: AsyncSession,
    session: AuthSession,
    *,
    on_answer: AnswerSink | None = None,
) -> ChatResponse:
    from app.features.subscriptions import ai_credits

    # No per-minute cap: model answers cost AI credits, and one answer per user runs at a time.
    async with ai_credits.answering(ctx):
        return await _chat(body, ctx, db, session, on_answer=on_answer)


async def _chat(
    body: ChatInput,
    ctx: StudioContext,
    db: AsyncSession,
    session: AuthSession,
    *,
    on_answer: AnswerSink | None = None,
) -> ChatResponse:
    from app.features.subscriptions import ai_credits

    settings = get_settings()
    backend = settings.assistant_backend
    if body.thread_id is not None:
        await lifecycle.require_thread(db, ctx, body.thread_id)
    message = body.message.strip()
    if refused := guardrails.refusal(message, body.language):
        return ChatResponse(answer=refused)
    if body.document is not None:
        return knowledge.document_answer(message, body.document)
    if body.record is not None:
        from app.features.assistant.records import answer_record

        return await answer_record(body, ctx, db, session)
    if (reply := await direct_read(body, ctx, db, session)) is not None:
        return reply
    from app.features.assistant.insights import answer_insight

    if (insight := await answer_insight(db, ctx, session, message)) is not None:
        return insight
    if (policy_reply := await knowledge.studio_policy_answer(db, ctx, session, message)) is not None:
        return policy_reply
    if (help_reply := knowledge.handbook_answer(message)) is not None:
        return help_reply
    english = body.language in ("auto", "en")
    allow_edit = ctx.can(Capability.CLIENTS_READ) and ctx.can(Capability.CLIENTS_WRITE)
    context: dict[str, list[dict[str, str]]] = {}
    named = SIMPLE_CLIENT.fullmatch(message.rstrip(".")) if english and allow_edit else None
    client_change = CLIENT_FIELD_CHANGE.fullmatch(message.rstrip(".")) if english and allow_edit else None
    catalogue_price = (
        CATALOGUE_PRICE.fullmatch(message.rstrip(".")) if english and ctx.studio.country == "IN" else None
    )
    blocked = re.fullmatch(r"block (?:date )?(\d{4}-\d{2}-\d{2})[.]?", message.casefold())
    whatsapp = re.fullmatch(
        r"(?:send (quote)|remind (invoice)) ([a-z0-9-]{1,40})(?: on whatsapp)?[.]?", message, re.I
    )
    task = SIMPLE_TASK.fullmatch(message.rstrip(".")) if english else None
    if task:
        draft = Draft(answer="Review the new task.", create=NewTask(kind="task", name=task[1]))
    elif named and len(named[1]) <= 120:
        draft = Draft(answer="Review the new client.", create=NewClient(kind="client", name=named[1]))
    elif client_change:
        matching = list(
            await db.scalars(
                select(Client.id)
                .where(
                    Client.studio_id == ctx.studio_id,
                    func.lower(Client.full_name) == client_change[1].strip().lower(),
                )
                .limit(2)
            )
        )
        if len(matching) != 1:
            return ChatResponse(answer="I need one matching client. Use the exact full name or open Clients.")
        client_id = matching[0]
        context = {"clients": [{"id": str(client_id)}]}
        draft = Draft(
            answer="Review the client change.",
            edit=Edit(
                client_id=client_id,
                field="city" if client_change[2].lower() == "city" else "company",
                value=client_change[3].strip(),
            ),
        )
    elif catalogue_price:
        draft = Draft(
            answer="Review the price change.",
            create=UpdateCataloguePrice(
                kind="catalogue price",
                item="service" if catalogue_price[1].lower() == "service" else "package",
                name=catalogue_price[2].strip(),
                price_paise=int(catalogue_price[3]) * 100,
            ),
        )
    elif blocked:
        try:
            day = date.fromisoformat(blocked[1])
        except ValueError:
            return ChatResponse(answer="Enter a valid date in YYYY-MM-DD format.")
        draft = Draft(answer="Review this date block.", create=BlockDate(kind="date block", day=day))
    elif whatsapp:
        document = "quote" if whatsapp[1] else "invoice"
        draft = Draft(
            answer="Review the WhatsApp draft.",
            create=ShareByWhatsApp(kind="WhatsApp draft", document=document, number=whatsapp[3]),
        )
    else:
        timing = runtime.current_timing.get()
        if timing:
            timing.route = "intent" if backend == "ollama" else "legacy"
        if (
            backend == "off"
            or (backend == "anthropic" and not settings.anthropic_api_key)
            or (backend == "sarvam" and not settings.sarvam_api_key)
        ):
            raise ConflictError(
                "The studio assistant needs an enabled AI provider.", code="assistant_unavailable"
            )
        # Only model calls cost an AI credit; database lookups are free.
        await ai_credits.spend(ctx)
        if backend == "ollama":
            if analysis_question(message):
                return await grounded_reply(body, ctx, db, session)
            history = await recent_turns(db, ctx, limit=2, thread_id=body.thread_id)
            prior = [question for question, _ in history]
            context = await build_context(db, ctx, f"{message} {prior[-1]}" if prior else message)
            today = clients.studio_today(ctx)
            await db.commit()
            async with runtime.inference():
                intent = await extract_intent(message, context, prior, today)
            if intent.lookup == "analysis":
                return await grounded_reply(body, ctx, db, session)
            if intent.lookup:
                command = INTENT_READS.get(intent.lookup)
                language = request_language(body)
                if intent.lookup == "client":
                    command = f"Find client {intent.argument}"
                elif intent.lookup == "availability":
                    try:
                        day = date.fromisoformat(intent.argument or "")
                    except ValueError:
                        day = None
                    command = f"Check availability on {day}" if day else None
                if command:
                    recognized = body.model_copy(update={"message": command, "language": language})
                    if (reply := await direct_read(recognized, ctx, db, session)) is not None:
                        return reply
                return ChatResponse(answer=UNSUPPORTED_REPLY.get(language, UNSUPPORTED_REPLY["en"]))
            draft = Draft(answer="Review the proposed change.", edit=intent.edit, create=intent.create)
        else:
            history = await recent_turns(db, ctx, thread_id=body.thread_id)
            # The last few turns go word for word; older ones only as a short summary.
            earlier = (
                earlier_summary(
                    await recent_turns(
                        db,
                        ctx,
                        limit=EARLIER_TURNS,
                        offset=HISTORY_TURNS,
                        thread_id=body.thread_id,
                    )
                )
                if len(history) == HISTORY_TURNS
                else None
            )
            # A follow-up ("and her phone?") names its subject in the previous question, so that
            # question also steers which records are retrieved, after the current one.
            context = await build_context(db, ctx, f"{message} {history[-1][0]}" if history else message)
            today = clients.studio_today(ctx)
            # Release the read connection before waiting on the provider.
            await db.commit()
            draft = await draft_response(
                message,
                context,
                allow_edit,
                body.language,
                today=today,
                history=history,
                earlier=earlier,
                on_answer=on_answer,
            )
    if draft.create and draft.edit:
        return ChatResponse(answer="Ask for one change at a time.")
    if draft.create:
        create = draft.create
        require_creation_access(create, ctx)
        order_revision = None
        kind = creation_name(create)
        discriminator = "operation" if isinstance(create, NewService) else "kind"
        changes = [
            Change(
                field=field,
                before=None,
                after=value if isinstance(value, str) else json.dumps(value, ensure_ascii=False),
            )
            for field, value in create.model_dump(
                mode="json", exclude={discriminator}, exclude_none=True
            ).items()
            if value != []
        ]
        for change in changes:
            if change.field.endswith("_paise") and change.after:
                change.field = change.field.removesuffix("_paise")
                change.after = format_money(int(change.after), ctx.studio.country)
        answer = "I drafted a change for review."
        if isinstance(create, NewBooking):
            if create.prepare_quotation and not re.search(r"\bquot(?:e|ation)s?\b|कोटेशन", message, re.I):
                return ChatResponse(answer="Please specify whether you want a quotation draft.")
            if create.payment_plan and not re.search(
                r"\b(?:payment (?:plan|schedule)|install?ments?|instalments?)\b|किस्त|भुगतान योजना",
                message,
                re.I,
            ):
                return ChatResponse(
                    answer="Please confirm the instalments and their amounts in your request."
                )
            if booking_billing(create):
                await billing.ensure_unlocked(db, ctx, session)
            # Bind exactly named active crew to the signed review. Ignore model-supplied revisions.
            revisions = []
            for name in dict.fromkeys(create.crew_names):
                if not re.search(r"(?<!\w)" + re.escape(name.casefold()) + r"(?!\w)", message.casefold()):
                    return ChatResponse(answer="Please spell out each crew member's full name.")
                crew = list(
                    await db.scalars(
                        select(CrewMember)
                        .where(
                            CrewMember.studio_id == ctx.studio_id,
                            func.lower(CrewMember.name) == name.lower(),
                            CrewMember.is_active.is_(True),
                        )
                        .limit(2)
                    )
                )
                if len(crew) != 1:
                    return ChatResponse(
                        answer="A crew name is missing or ambiguous. Use the exact name in Crew."
                    )
                revisions.append(BookingCrewRevision(id=crew[0].id, updated_at=crew[0].updated_at))
            create = create.model_copy(update={"crew_revisions": revisions})
            changes = [
                change
                for change in changes
                if change.field
                not in (
                    "crew_names",
                    "crew_revisions",
                    "payment_plan",
                    "prepare_quotation",
                )
            ]
            if revisions:
                changes.append(Change(field="crew", before=None, after=", ".join(create.crew_names)))
            for item in create.payment_plan:
                changes.append(
                    Change(
                        field=item.label,
                        before=None,
                        after=(
                            f"{format_money(item.amount_paise, ctx.studio.country)}"
                            f" · {item.due_on or 'No due date'}"
                        ),
                    )
                )
            if create.prepare_quotation:
                changes.append(Change(field="quotation", before=None, after="Prepare a draft for review"))
            scope = "leads" if create.lead_id else "clients"
            target = next(
                (
                    row
                    for row in context.get(scope, [])
                    if row.get("id") == str(create.lead_id or create.client_id)
                ),
                None,
            )
            if target is None:
                return ChatResponse(
                    answer="I could not verify that client or enquiry. Include the exact name."
                )
            changes = [
                change
                for change in changes
                if change.field not in ("client_id", "lead_id", "expected_lead_client_id")
            ]
            matching_names = [
                row for row in context.get(scope, []) if row["title"].casefold() == target["title"].casefold()
            ]
            if len(matching_names) > 1:
                if scope == "clients":
                    proposal_id = uuid.uuid4()
                    choices = []
                    for index, row in enumerate(matching_names, 1):
                        label = " · ".join(filter(None, (row["title"], row.get("city"), row.get("company"))))
                        choice = create.model_copy(update={"client_id": uuid.UUID(row["id"])})
                        choices.append(
                            ProposalChoice(
                                label=f"{index}. {label}",
                                proposal=creation_proposal(
                                    ctx,
                                    choice,
                                    "Create booking",
                                    [Change(field="client", before=None, after=label), *changes],
                                    proposal_id=proposal_id,
                                ),
                            )
                        )
                    warnings = await booking_warnings(db, ctx, create.event_date)
                    return ChatResponse(
                        answer=f"Several clients match. Choose one. {warnings}",
                        choices=choices,
                        links=[
                            ChatLink(
                                label=f"Open client record {index}", url=f"/clients/{uuid.UUID(row['id'])}"
                            )
                            for index, row in enumerate(matching_names, 1)
                        ],
                    )
                return ChatResponse(answer="Several enquiries match. Include the event date to identify one.")
            changes.insert(0, Change(field=scope[:-1], before=None, after=target["title"]))
            if create.lead_id:
                lead = await db.scalar(
                    select(Lead).where(Lead.id == create.lead_id, Lead.studio_id == ctx.studio_id)
                )
                if lead is None or lead.status in ("converted", "closed"):
                    return ChatResponse(answer="This enquiry is closed or already converted.")
                create = create.model_copy(update={"expected_lead_client_id": lead.client_id})
                if lead.client_id:
                    linked = await clients.get_client(db, ctx, lead.client_id)
                    changes.insert(1, Change(field="existing client", before=None, after=linked.full_name))
                else:
                    ctx.require(Capability.CLIENTS_WRITE)
                    changes.insert(1, Change(field="new client", before=None, after=lead.name))
            answer = await booking_warnings(db, ctx, create.event_date)
        if isinstance(create, (RecordPayment, RecordExpense, AssignCrew, AddPaymentPlan, UpdateDelivery)):
            order = next(
                (row for row in context.get("bookings", []) if row.get("id") == str(create.order_id)), None
            )
            if order is None:
                return ChatResponse(
                    answer="I could not verify that booking. Include its exact title or number."
                )
            if backend == "ollama" and not any(
                order[field].casefold() in message.casefold()
                for field in ("title", "number")
                if order.get(field)
            ):
                return ChatResponse(answer="Include the exact booking title or number to review this change.")
            current_order = await db.scalar(
                select(Order).where(Order.id == create.order_id, Order.studio_id == ctx.studio_id)
            )
            if current_order is None:
                raise NotFoundError("Booking not found.")
            order_revision = (current_order.id, current_order.updated_at.isoformat())
            changes = [change for change in changes if change.field != "order_id"]
            changes.insert(
                0, Change(field="booking", before=None, after=f"{order['number']} · {order['title']}")
            )
        if isinstance(create, AssignCrew):
            function, crew_member = await crew_targets(db, ctx, create)
            create = create.model_copy(
                update={
                    "function_id": function.id,
                    "function_revision": function.updated_at,
                    "crew_id": crew_member.id,
                    "crew_revision": crew_member.updated_at,
                }
            )
            changes = [
                change for change in changes if change.field in ("booking", "function_name", "crew_name")
            ]
        if isinstance(create, AddPaymentPlan):
            changes = [change for change in changes if change.field != "items"]
            changes.extend(
                Change(
                    field=item.label,
                    before=None,
                    after=(
                        f"{format_money(item.amount_paise, ctx.studio.country)} · "
                        f"{item.due_on or 'No due date'}"
                    ),
                )
                for item in create.items
            )
        summary = f"Create {kind}"
        if isinstance(create, (RecordPayment, RecordExpense)):
            summary = f"Record {kind}"
        elif isinstance(create, ShareByWhatsApp):
            await billing.ensure_unlocked(db, ctx, session)
            share_model = Invoice if create.document == "invoice" else Quotation
            share_target = (
                await db.execute(
                    select(share_model.id, share_model.updated_at, Client.updated_at)
                    .join(Client, Client.id == share_model.client_id)
                    .where(
                        share_model.studio_id == ctx.studio_id,
                        func.lower(share_model.number) == create.number.lower(),
                    )
                )
            ).one_or_none()
            if share_target is None:
                return ChatResponse(answer="I couldn't find that document. Check its exact number.")
            target_id, updated_at, recipient_updated_at = share_target
            create = create.model_copy(
                update={
                    "target_id": target_id,
                    "expected_updated_at": updated_at,
                    "recipient_updated_at": recipient_updated_at,
                }
            )
            changes = [change for change in changes if change.field in ("document", "number")]
            summary = f"Prepare {create.document} on WhatsApp"
        elif isinstance(create, (BlockDate, InviteMember, AssignCrew)):
            summary = {
                "date block": "Block date",
                "team invitation": "Send team invitation",
                "crew assignment": "Assign crew",
            }[kind]
        elif isinstance(create, UpdateDelivery):
            visible = await deliverables.list_for_order(db, ctx, create.order_id)
            matches = [row for row in visible if row.name.casefold() == create.deliverable_name.casefold()]
            if len(matches) != 1:
                return ChatResponse(answer="Use the exact name of one deliverable on that booking.")
            delivery_target = matches[0]
            create = create.model_copy(
                update={"target_id": delivery_target.id, "expected_updated_at": delivery_target.updated_at}
            )
            summary = f"Update {delivery_target.name}"
            changes = [
                Change(
                    field="booking",
                    before=None,
                    after=f"{delivery_target.order_number} · {delivery_target.order_title}",
                ),
                Change(
                    field="delivery status",
                    before=deliverables.STATUS_LABEL[delivery_target.status],
                    after=deliverables.STATUS_LABEL[create.status],
                ),
            ]
        elif isinstance(create, UpdateCataloguePrice):
            price_row = await catalogue_price_target(db, ctx, create)
            create = create.model_copy(
                update={
                    "expected_price_paise": price_row.price_paise,
                    "target_id": price_row.id,
                    "expected_updated_at": price_row.updated_at,
                }
            )
            summary = f"Update price for {price_row.name}"
            changes = [
                Change(
                    field="price",
                    before=format_money(price_row.price_paise, ctx.studio.country)
                    if price_row.price_paise is not None
                    else None,
                    after=format_money(create.price_paise, ctx.studio.country),
                )
            ]
        return ChatResponse(
            answer=answer,
            proposal=creation_proposal(ctx, create, summary, changes, order_revision=order_revision),
        )
    edit = draft.edit
    if not edit:
        return ChatResponse(answer=draft.answer)
    available = {str(row.get("id")) for row in context.get("clients", [])}
    if not allow_edit or str(edit.client_id) not in available:
        return ChatResponse(answer="I could not verify an editable client. Name the client and try again.")
    client = await clients.get_client(db, ctx, edit.client_id)
    if backend == "ollama" and client.full_name.casefold() not in message.casefold():
        return ChatResponse(answer="Include the exact client name to review this change.")
    duplicates = list(
        await db.scalars(
            select(Client.id)
            .where(
                Client.studio_id == ctx.studio_id,
                func.lower(Client.full_name) == client.full_name.lower(),
            )
            .limit(2)
        )
    )
    if len(duplicates) > 1:
        return ChatResponse(
            answer="Multiple clients share that name. Open the correct client in Clients to edit it."
        )
    after = getattr(validated_edit(edit), edit.field)
    before = getattr(client, edit.field)
    if not after or after == before:
        return ChatResponse(answer="The client already has that value.")
    token = security.sign_payload(
        secret(),
        {
            "kind": "assistant.client_edit",
            "studio": str(ctx.studio_id),
            "user": str(ctx.user.id),
            "proposal_id": str(uuid.uuid4()),
            "tracked": True,
            "edit": edit.model_copy(update={"value": after}).model_dump(mode="json"),
            "before": before,
            "updated_at": client.updated_at.isoformat(),
        },
        ttl_seconds=300,
    )
    return ChatResponse(
        answer="I drafted a change for review.",
        proposal=Proposal(
            token=token,
            summary=f"Update {client.full_name}",
            changes=[Change(field=edit.field, before=before, after=after)],
        ),
    )


async def apply(body: ApplyInput, ctx: StudioContext, db: AsyncSession, session: AuthSession) -> ChatResponse:
    payload = security.verify_signed_payload(secret(), body.token)
    if (
        not payload
        or payload.get("kind") not in ("assistant.client_edit", "assistant.create")
        or payload.get("studio") != str(ctx.studio_id)
        or payload.get("user") != str(ctx.user.id)
    ):
        raise NotFoundError("This proposal is invalid or has expired.")
    if payload["kind"] == "assistant.create":
        try:
            creation = CREATE.validate_python(payload.get("create"))
        except ValidationError:
            raise NotFoundError("This proposal is invalid or has expired.") from None
        require_creation_access(creation, ctx)
        if isinstance(creation, (RecordPayment, RecordExpense, ShareByWhatsApp, AddPaymentPlan)) or (
            isinstance(creation, NewBooking) and booking_billing(creation)
        ):
            await billing.ensure_unlocked(db, ctx, session)
    action_id = None
    if payload.get("tracked"):
        action_id = uuid.UUID(payload["proposal_id"])
        action = await lifecycle.locked_action(db, ctx, action_id)
        review = lifecycle.read_review(action)
        tokens = [choice["proposal"]["token"] for choice in review.get("choices", [])]
        if review.get("proposal"):
            tokens.append(review["proposal"]["token"])
        if body.token not in tokens:
            raise NotFoundError("This proposal is invalid or has expired.")
    try:
        result = await _apply(payload, ctx, db)
    except AppError as error:
        if action_id and error.status_code in (400, 404, 409, 422):
            await db.rollback()
            await lifecycle.finish(db, action_id, failure=True)
        raise
    if action_id:
        await lifecycle.finish(db, action_id)
    return result


async def _apply(payload: dict[str, Any], ctx: StudioContext, db: AsyncSession) -> ChatResponse:
    if payload["kind"] == "assistant.create":
        try:
            proposal_id = uuid.UUID(payload["proposal_id"])
            create = CREATE.validate_python(payload.get("create"))
        except ValidationError, ValueError, KeyError, TypeError, AttributeError:
            raise NotFoundError("This proposal is invalid or has expired.") from None
        require_creation_access(create, ctx)
        if bound_order := payload.get("order_revision"):
            order = await db.scalar(
                select(Order)
                .where(
                    Order.id == uuid.UUID(bound_order[0]),
                    Order.studio_id == ctx.studio_id,
                )
                .with_for_update()
            )
            if order is None or order.updated_at.isoformat() != bound_order[1]:
                raise ConflictError(
                    "This booking changed after the proposal. Ask again.", code="assistant_stale"
                )
        # Use the audit row's primary key to claim the proposal in the same transaction as creation.
        claimed = await db.scalar(
            insert(AuditLog)
            .values(
                id=proposal_id,
                studio_id=ctx.studio_id,
                actor_user_id=ctx.user.id,
                action="assistant.creation_confirmed",
                entity_type="assistant_proposal",
                data={"kind": creation_name(create)},
            )
            .on_conflict_do_nothing(index_elements=[AuditLog.id])
            .returning(AuditLog.id)
        )
        if claimed is None:
            raise ConflictError("This proposal was already applied.", code="assistant_stale")
        if isinstance(create, NewClient):
            await clients.create_client(
                db,
                ctx,
                schemas.ClientCreate(
                    full_name=create.name,
                    city=create.city,
                    company=create.company,
                ),
            )
            return ChatResponse(answer="The client was created.")
        if isinstance(create, NewTask):
            await crm.save_task(
                db, ctx, crm.TaskIn(title=create.name, priority=create.priority, remind=False)
            )
        elif isinstance(create, NewBooking):
            warnings = await capacity.day_warnings(db, ctx, [create.event_date])
            if warnings:
                raise ConflictError("This date is blocked or at capacity. Review availability in Calendar.")
            lead = None
            client_id = create.client_id
            if create.lead_id:
                lead = await db.scalar(
                    select(Lead)
                    .where(Lead.id == create.lead_id, Lead.studio_id == ctx.studio_id)
                    .with_for_update()
                )
                if lead is None or lead.status in ("converted", "closed"):
                    raise ConflictError("This enquiry is closed or already converted.")
                if lead.client_id != create.expected_lead_client_id:
                    raise ConflictError(
                        "The enquiry's client changed. Ask for a fresh proposal.", code="assistant_stale"
                    )
                if lead.client_id is None:
                    new_client = await clients.create_client(
                        db,
                        ctx,
                        schemas.ClientCreate(
                            full_name=lead.name, phone=lead.phone, email=lead.email, notes=lead.message
                        ),
                        commit=False,
                    )
                    lead.client_id = new_client.id
                client_id = lead.client_id
                lead.status = "converted"
            assert client_id is not None
            crew_ids = []
            for crew_revision in sorted(create.crew_revisions, key=lambda entry: entry.id):
                crew = await db.scalar(
                    select(CrewMember)
                    .where(
                        CrewMember.id == crew_revision.id,
                        CrewMember.studio_id == ctx.studio_id,
                        CrewMember.is_active.is_(True),
                    )
                    .with_for_update()
                )
                if crew is None or crew.updated_at != crew_revision.updated_at:
                    raise ConflictError(
                        "Crew changed since review. Ask for a fresh proposal.", code="assistant_stale"
                    )
                crew_ids.append(crew.id)
            booking = await bookings.create_order(
                db,
                ctx,
                booking_schemas.OrderCreate(
                    client_id=client_id,
                    title=create.title,
                    total_amount_paise=create.total_amount_paise,
                    functions=[
                        booking_schemas.FunctionIn(
                            name=create.function_name or "Event",
                            event_date=create.event_date,
                            crew_ids=crew_ids,
                        )
                    ],
                ),
                commit=not booking_billing(create),
            )
            completed = ["Booking created."]
            links = [ChatLink(label="Open booking", url=f"/bookings/{booking.id}")]
            if crew_ids:
                completed.append("Crew assigned.")
            if create.payment_plan:
                await plan.save_plan(
                    db,
                    ctx,
                    booking.id,
                    billing_schemas.PaymentPlanIn(items=create.payment_plan),
                    commit=False,
                )
                completed.append("Payment plan saved.")
            if create.prepare_quotation:
                await documents.build_quotation(
                    db,
                    ctx,
                    billing_schemas.QuotationBuildIn(order_id=booking.id),
                    commit=False,
                )
                links.append(ChatLink(label="Review quotation draft", url="/billing/quotations"))
                completed.append("Quotation draft prepared.")
            if booking_billing(create):
                await db.commit()
            return ChatResponse(
                answer=" ".join(completed) if len(completed) > 1 else "The booking was created.",
                links=links,
            )
        elif isinstance(create, AddPaymentPlan):
            order = await db.scalar(
                select(Order)
                .where(Order.id == create.order_id, Order.studio_id == ctx.studio_id)
                .with_for_update()
            )
            if order is None:
                raise NotFoundError("Booking not found.")
            if await db.scalar(
                select(PaymentPlanItem.id).where(PaymentPlanItem.order_id == order.id).limit(1)
            ):
                raise ConflictError("This booking already has a payment plan. Review it on the booking page.")
            if sum(item.amount_paise for item in create.items) != order.total_amount_paise:
                raise ConflictError("The instalments must add up to the booking total.")
            await plan.save_plan(db, ctx, order.id, billing_schemas.PaymentPlanIn(items=create.items))
            return ChatResponse(answer="Payment plan created.")
        elif isinstance(create, RecordPayment):
            recorded = await billing.create_payment(
                db, ctx, billing_schemas.PaymentIn.model_validate(create.model_dump())
            )
            return ChatResponse(answer="Payment recorded.", payment_id=recorded.id)
        elif isinstance(create, RecordExpense):
            await billing.save_expense(db, ctx, billing_schemas.ExpenseIn.model_validate(create.model_dump()))
        elif isinstance(create, UpdateDelivery):
            delivery = await db.scalar(
                select(deliverables.Deliverable)
                .where(
                    deliverables.Deliverable.id == create.target_id,
                    deliverables.Deliverable.studio_id == ctx.studio_id,
                    deliverables.Deliverable.order_id == create.order_id,
                )
                .with_for_update()
            )
            if delivery is None or delivery.updated_at != create.expected_updated_at:
                raise ConflictError(
                    "The deliverable changed. Ask for a fresh proposal.", code="assistant_stale"
                )
            details = deliverables.DeliverableIn.model_validate(delivery, from_attributes=True)
            await deliverables.update(
                db, ctx, delivery.id, details.model_copy(update={"status": create.status})
            )
            return ChatResponse(
                answer="Delivery status updated.",
                links=[ChatLink(label="Open booking", url=f"/bookings/{create.order_id}")],
            )
        elif isinstance(create, UpdateCataloguePrice):
            row = await catalogue_price_target(db, ctx, create, lock=True)
            if row.price_paise != create.expected_price_paise or (
                create.expected_updated_at is not None and row.updated_at != create.expected_updated_at
            ):
                raise ConflictError(
                    "The price changed since this proposal. Ask again.", code="assistant_stale"
                )
            if isinstance(row, StudioPackage):
                package = catalogue_schemas.PackageIn.model_validate(row, from_attributes=True)
                await catalogue.save_package(
                    db, ctx, package.model_copy(update={"price_paise": create.price_paise}), row.id
                )
            else:
                service = catalogue_schemas.ServiceIn.model_validate(row, from_attributes=True)
                await catalogue.save_service(
                    db, ctx, service.model_copy(update={"price_paise": create.price_paise}), row.id
                )
            return ChatResponse(answer="Catalogue price updated.")
        elif isinstance(create, InviteMember):
            await team.invite(db, ctx, create)
            return ChatResponse(answer="Team invitation sent.")
        elif isinstance(create, AssignCrew):
            function, crew_member = await crew_targets(db, ctx, create, lock=True)
            if create.function_id and (
                function.updated_at != create.function_revision
                or crew_member.updated_at != create.crew_revision
            ):
                raise ConflictError(
                    "The function or crew member changed. Ask for a new proposal.", code="assistant_stale"
                )
            if await db.get(FunctionCrew, (function.id, crew_member.id)) is None:
                await bookings.update_function(
                    db,
                    ctx,
                    create.order_id,
                    function.id,
                    booking_schemas.FunctionUpdate(
                        crew_details=[booking_schemas.CrewAssignmentIn(crew_member_id=crew_member.id)]
                    ),
                )
            else:
                await db.commit()
            return ChatResponse(answer="Crew assignment confirmed.")
        elif isinstance(create, BlockDate):
            await capacity.set_limit(
                db, ctx, create.day, capacity.DayLimitIn(max_functions=0, note=create.note)
            )
            return ChatResponse(answer=f"**{create.day}** is blocked.")
        elif isinstance(create, ShareByWhatsApp):
            if create.target_id:
                document = Invoice if create.document == "invoice" else Quotation
                revision = (
                    await db.execute(
                        select(document.updated_at, Client.updated_at)
                        .join(Client, Client.id == document.client_id)
                        .where(document.id == create.target_id, document.studio_id == ctx.studio_id)
                        .with_for_update(of=(document, Client))
                    )
                ).one_or_none()
                if revision is None or (
                    revision[0] != create.expected_updated_at or revision[1] != create.recipient_updated_at
                ):
                    raise ConflictError(
                        "The document or recipient changed. Ask for a new draft.", code="assistant_stale"
                    )
            if create.document == "invoice":
                invoice_id = await db.scalar(
                    select(Invoice.id).where(
                        Invoice.studio_id == ctx.studio_id,
                        Invoice.id == create.target_id
                        if create.target_id
                        else func.lower(Invoice.number) == create.number.casefold(),
                    )
                )
                if invoice_id is None:
                    raise NotFoundError("Invoice not found.")
                reminder = await documents.payment_reminder(db, ctx, invoice_id)
                url = reminder.whatsapp_url
            else:
                quote_row = (
                    await db.execute(
                        select(Quotation, Client.phone)
                        .join(Client, Client.id == Quotation.client_id)
                        .where(
                            Quotation.studio_id == ctx.studio_id,
                            Quotation.id == create.target_id
                            if create.target_id
                            else func.lower(Quotation.number) == create.number.casefold(),
                        )
                    )
                ).one_or_none()
                if quote_row is None:
                    raise NotFoundError("Quote not found.")
                quotation, phone = quote_row
                share = await documents.create_share(
                    db,
                    ctx,
                    billing_schemas.ShareIn(
                        document_type=ShareDocument.QUOTATION,
                        document_id=quotation.id,
                    ),
                )
                digits = re.sub(r"[^0-9]", "", phone or "")
                text = share.message or f"{quotation.title}: {share.url}"
                url = f"https://wa.me/{digits}?text={quote(text, safe='')}"
            return ChatResponse(
                answer="Your message is ready to review and send in WhatsApp.",
                links=[ChatLink(label="Open WhatsApp draft", url=url)],
            )
        elif isinstance(create, NewLead):
            await crm.create_assistant_lead(db, ctx, create)
        elif isinstance(create, NewPackage):
            await catalogue.save_package(
                db, ctx, catalogue_schemas.PackageIn.model_validate(create.model_dump(exclude={"kind"}))
            )
        else:
            await catalogue.save_service(
                db, ctx, catalogue_schemas.ServiceIn.model_validate(create.model_dump(exclude={"operation"}))
            )
        return ChatResponse(answer=f"The {creation_name(create)} was created.")
    ctx.require(Capability.CLIENTS_READ)
    ctx.require(Capability.CLIENTS_WRITE)
    try:
        edit = Edit.model_validate(payload.get("edit"))
    except ValidationError:
        raise NotFoundError("This proposal is invalid or has expired.") from None
    if not isinstance(payload.get("updated_at"), str) or "before" not in payload:
        raise NotFoundError("This proposal is invalid or has expired.")
    update = validated_edit(edit)
    client = await db.scalar(
        select(Client)
        .where(
            Client.id == edit.client_id,
            Client.studio_id == ctx.studio_id,
        )
        .with_for_update()
    )
    if client is None:
        raise NotFoundError("Client not found.")
    if (
        client.updated_at.isoformat() != payload["updated_at"]
        or getattr(client, edit.field) != payload["before"]
    ):
        raise ConflictError("This client changed after the proposal. Ask again.", code="assistant_stale")
    audit.record(
        db,
        "assistant.client_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="client",
        entity_id=client.id,
        data={"field": edit.field},
    )
    if payload.get("tracked"):
        db.add(
            AuditLog(
                id=uuid.UUID(payload["proposal_id"]),
                studio_id=ctx.studio_id,
                actor_user_id=ctx.user.id,
                action="assistant.edit_confirmed",
                entity_type="client",
                entity_id=client.id,
                data={"field": edit.field},
            )
        )
    await clients.update_client(db, ctx, edit.client_id, update)
    return ChatResponse(answer="The client was updated.")
