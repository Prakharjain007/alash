"""Assistant orchestration and permission-checked mutations."""

import json
import re
import uuid
from datetime import date, timedelta
from urllib.parse import quote

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.core.region import format_money
from app.features.assistant import guardrails
from app.features.assistant.context import build_context
from app.features.assistant.models import AssistantExchange
from app.features.assistant.provider import (
    EARLIER_TURNS,
    HISTORY_TURNS,
    AnswerSink,
    draft_response,
    earlier_summary,
)
from app.features.assistant.schemas import (
    AddPaymentPlan,
    ApplyInput,
    AssignCrew,
    BlockDate,
    Change,
    ChatInput,
    ChatLink,
    ChatResponse,
    Creation,
    Draft,
    Edit,
    InviteMember,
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


def require_creation_access(create: Creation, ctx: StudioContext) -> None:
    if isinstance(create, NewBooking):
        ctx.require(Capability.BOOKINGS_WRITE)
        ctx.require(Capability.CLIENTS_READ)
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
    "which studio tasks are still open": "open tasks",
    "which tasks are open": "open tasks",
    "show me open tasks": "open tasks",
    "show me recent leads": "recent leads",
}
SIMPLE_CLIENT = re.compile(
    r"(?i:add a client named) ([A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*(?: [A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*){0,2})"
)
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
        r"बुकिंग(?:्स)? (?:थ[ीेा]|है[ंँ]?)"
    ),
}
CLIENT_LOOKUP = re.compile(r"(?:find|show(?: me)?) (?:the )?client (.+)")
MARKDOWN_CELL = str.maketrans({char: f"&#{ord(char)};" for char in "&|\\`*_~<>[]!"})


def lookup_table(title: str, columns: tuple[tuple[str, str], ...], rows: list[dict[str, str]]) -> str:
    if not rows:
        return f"**{title}**\n\nNo matching records found."
    header = "| " + " | ".join(label for _, label in columns) + " |"
    divider = "| " + " | ".join("---" for _ in columns) + " |"
    lines = [f"**{title}**", "", header, divider]
    for row in rows:
        values = [" ".join(row.get(key, "").split()).translate(MARKDOWN_CELL) or "—" for key, _ in columns]
        lines.append("| " + " | ".join(values) + " |")
    if len(rows) == 4:
        lines.extend(("", "Showing the first 4 matches."))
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
) -> Proposal:
    token = security.sign_payload(
        secret(),
        {
            "kind": "assistant.create",
            "studio": str(ctx.studio_id),
            "user": str(ctx.user.id),
            "proposal_id": str(proposal_id or uuid.uuid4()),
            "create": create.model_dump(mode="json"),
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
        func.lower(model.name) == change.name.casefold(),
    )
    row = await db.scalar(query.with_for_update() if lock else query)
    if not isinstance(row, (StudioPackage, StudioService)):
        raise NotFoundError("I could not find that active catalogue item. Use its exact name.")
    return row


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
    english = body.language in ("auto", "en")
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
                previous = period[1] in ("last", "पिछले")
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
    lookup = QUICK_LOOKUPS.get(LOOKUP_ALIASES.get(normalized, normalized)) if english else None
    if lookup and ctx.can(lookup[0]):
        _, query, category, title, columns = lookup
        records = await build_context(db, ctx, query)
        return ChatResponse(answer=lookup_table(title, columns, records.get(category, [])))

    client_lookup = CLIENT_LOOKUP.fullmatch(normalized) if english else None
    if client_lookup and ctx.can(Capability.CLIENTS_READ):
        name = client_lookup[1]
        records = await build_context(db, ctx, f"client {name}")
        matches = [
            row for row in records.get("clients", []) if " ".join(row["title"].casefold().split()) == name
        ]
        if matches:
            return ChatResponse(
                answer=lookup_table(
                    "Matching clients",
                    (("title", "Client"), ("city", "City"), ("company", "Company")),
                    matches,
                )
            )

    return None


async def recent_turns(
    db: AsyncSession, ctx: StudioContext, *, limit: int = HISTORY_TURNS, offset: int = 0
) -> list[tuple[str, str]]:
    """This member's latest exchanges in this studio, oldest first (`offset` skips the newest).

    Keyed by membership (one per person per studio) and the membership's access version, exactly
    like the history panel, so nothing from another studio or from before a role change is sent.
    """
    rows = await db.execute(
        select(AssistantExchange.question, AssistantExchange.answer)
        .where(
            AssistantExchange.membership_id == ctx.membership.id,
            AssistantExchange.access_updated_at == ctx.membership.updated_at,
        )
        .order_by(AssistantExchange.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [(question, answer) for question, answer in reversed(rows.all())]


def remember(db: AsyncSession, ctx: StudioContext, body: ChatInput, result: ChatResponse) -> bool:
    """Queue the exchange for this member's history. Billing lookups behind the passcode are not kept."""
    message = body.message.strip()
    if not message or message.casefold().rstrip("?.") in OVERDUE_QUESTIONS:
        return False
    db.add(
        AssistantExchange(
            membership_id=ctx.membership.id,
            access_updated_at=ctx.membership.updated_at,
            question=body.message,
            answer=result.answer,
        )
    )
    return True


async def chat(
    body: ChatInput,
    ctx: StudioContext,
    db: AsyncSession,
    session: AuthSession,
    *,
    on_answer: AnswerSink | None = None,
) -> ChatResponse:
    settings = get_settings()
    backend = settings.assistant_backend
    await rate_limit.hit(f"assistant:user:{ctx.user.id}", limit=15, window_seconds=60)
    message = body.message.strip()
    if refused := guardrails.refusal(message):
        return ChatResponse(answer=refused)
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
            ),
            links=[
                ChatLink(label=f"Open {number}", url=f"/bookings/{order_id}")
                for order_id, number in {row.order_id: row.order_number for row in rows}.items()
            ],
        )
    availability = re.fullmatch(
        r"(?:check availability(?: on)?|is) (\d{4}-\d{2}-\d{2})(?: free)?[?.]?", message.casefold()
    )
    if availability and body.language in ("en", "auto"):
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
        balance = (Invoice.total_paise - paid).label("balance")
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
        return ChatResponse(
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
            ),
        )
    if (reply := await deterministic_reply(body, ctx, db)) is not None:
        return reply
    english = body.language in ("auto", "en")
    if (
        backend == "off"
        or (backend == "anthropic" and not settings.anthropic_api_key)
        or (backend == "sarvam" and not settings.sarvam_api_key)
    ):
        raise ConflictError(
            "The studio assistant needs an enabled AI provider.", code="assistant_unavailable"
        )
    allow_edit = ctx.can(Capability.CLIENTS_READ) and ctx.can(Capability.CLIENTS_WRITE)
    context: dict[str, list[dict[str, str]]] = {}
    named = SIMPLE_CLIENT.fullmatch(message.rstrip(".")) if english and allow_edit else None
    blocked = re.fullmatch(r"block (?:date )?(\d{4}-\d{2}-\d{2})[.]?", message.casefold())
    whatsapp = re.fullmatch(
        r"(?:send (quote)|remind (invoice)) ([a-z0-9-]{1,40})(?: on whatsapp)?[.]?", message, re.I
    )
    if named and len(named[1]) <= 120:
        draft = Draft(answer="Review the new client.", create=NewClient(kind="client", name=named[1]))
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
        # Only model calls count toward the studio's daily AI allowance; database lookups are free.
        await rate_limit.hit(
            f"assistant:studio:{ctx.studio_id}", limit=settings.ai_daily_limit, window_seconds=86400
        )
        history = await recent_turns(db, ctx)
        # The last few turns go word for word; older ones only as a short summary.
        earlier = (
            earlier_summary(await recent_turns(db, ctx, limit=EARLIER_TURNS, offset=HISTORY_TURNS))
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
            changes = [change for change in changes if change.field != "order_id"]
            changes.insert(
                0, Change(field="booking", before=None, after=f"{order['number']} · {order['title']}")
            )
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
            create = create.model_copy(update={"expected_price_paise": price_row.price_paise})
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
            proposal=creation_proposal(ctx, create, summary, changes),
        )
    edit = draft.edit
    if not edit:
        return ChatResponse(answer=draft.answer)
    available = {str(row.get("id")) for row in context.get("clients", [])}
    if not allow_edit or str(edit.client_id) not in available:
        return ChatResponse(answer="I could not verify an editable client. Name the client and try again.")
    client = await clients.get_client(db, ctx, edit.client_id)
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
            proposal_id = uuid.UUID(payload["proposal_id"])
            create = CREATE.validate_python(payload.get("create"))
        except ValidationError, ValueError, KeyError, TypeError, AttributeError:
            raise NotFoundError("This proposal is invalid or has expired.") from None
        require_creation_access(create, ctx)
        if isinstance(create, (RecordPayment, RecordExpense, ShareByWhatsApp, AddPaymentPlan)):
            await billing.ensure_unlocked(db, ctx, session)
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
            booking = await bookings.create_order(
                db,
                ctx,
                booking_schemas.OrderCreate(
                    client_id=client_id,
                    title=create.title,
                    total_amount_paise=create.total_amount_paise,
                    functions=[
                        booking_schemas.FunctionIn(
                            name=create.function_name or "Event", event_date=create.event_date
                        )
                    ],
                ),
            )
            return ChatResponse(
                answer="The booking was created.",
                links=[ChatLink(label="Open booking", url=f"/bookings/{booking.id}")],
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
            await billing.create_payment(
                db, ctx, billing_schemas.PaymentIn.model_validate(create.model_dump())
            )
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
            if row.price_paise != create.expected_price_paise:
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
            functions = (
                await db.scalars(
                    select(EventFunction.id)
                    .where(
                        EventFunction.studio_id == ctx.studio_id,
                        EventFunction.order_id == create.order_id,
                        func.lower(EventFunction.name) == create.function_name.casefold(),
                    )
                    .limit(2)
                )
            ).all()
            crew = (
                await db.scalars(
                    select(CrewMember.id)
                    .where(
                        CrewMember.studio_id == ctx.studio_id,
                        CrewMember.is_active.is_(True),
                        func.lower(CrewMember.name) == create.crew_name.casefold(),
                    )
                    .limit(2)
                )
            ).all()
            if len(functions) != 1 or len(crew) != 1:
                raise ConflictError("I could not identify one function and one crew member. Check the names.")
            if await db.get(FunctionCrew, (functions[0], crew[0])) is None:
                await bookings.update_function(
                    db,
                    ctx,
                    create.order_id,
                    functions[0],
                    booking_schemas.FunctionUpdate(
                        crew_details=[booking_schemas.CrewAssignmentIn(crew_member_id=crew[0])]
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
            if create.document == "invoice":
                invoice_id = await db.scalar(
                    select(Invoice.id).where(
                        Invoice.studio_id == ctx.studio_id,
                        func.lower(Invoice.number) == create.number.casefold(),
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
                            func.lower(Quotation.number) == create.number.casefold(),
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
    await clients.update_client(db, ctx, edit.client_id, update)
    return ChatResponse(answer="The client was updated.")
