"""Assistant orchestration and permission-checked mutations."""

import re
import uuid
from datetime import timedelta

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Capability
from app.features.assistant.context import build_context
from app.features.assistant.provider import draft_response
from app.features.assistant.schemas import (
    ApplyInput,
    Change,
    ChatInput,
    ChatResponse,
    Draft,
    Edit,
    NewClient,
    NewTask,
    Proposal,
)
from app.features.audit import service as audit
from app.features.audit.models import AuditLog
from app.features.bookings.models import EventFunction, Order, OrderStatus
from app.features.clients import schemas
from app.features.clients import service as clients
from app.features.clients.models import Client
from app.features.crm import service as crm
from app.features.studios.dependencies import StudioContext

CREATE = TypeAdapter(NewClient | NewTask)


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
    "en": re.compile(r"how many clients(?: do (?:i|we) have| are there)?|(?:total )?client count"),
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


async def chat(body: ChatInput, ctx: StudioContext, db: AsyncSession) -> ChatResponse:
    settings = get_settings()
    backend = settings.assistant_backend
    await rate_limit.hit(f"assistant:user:{ctx.user.id}", limit=15, window_seconds=60)
    await rate_limit.hit(
        f"assistant:studio:{ctx.studio_id}", limit=settings.ai_daily_limit, window_seconds=86400
    )
    message = body.message.strip()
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
    if named and len(named[1]) <= 120:
        draft = Draft(answer="Review the new client.", create=NewClient(kind="client", name=named[1]))
    else:
        context = await build_context(db, ctx, message)
        # Release the read connection before waiting on the provider.
        await db.commit()
        draft = await draft_response(message, context, allow_edit, body.language)
    if draft.create and draft.edit:
        return ChatResponse(answer="Ask for one change at a time.")
    if draft.create:
        if not allow_edit:
            return ChatResponse(answer="You do not have permission to create clients or tasks.")
        create = draft.create
        changes = [
            Change(field=field, before=None, after=value)
            for field, value in create.model_dump(mode="json", exclude={"kind"}, exclude_none=True).items()
        ]
        token = security.sign_payload(
            secret(),
            {
                "kind": "assistant.create",
                "studio": str(ctx.studio_id),
                "user": str(ctx.user.id),
                "proposal_id": str(uuid.uuid4()),
                "create": create.model_dump(mode="json"),
            },
            ttl_seconds=300,
        )
        return ChatResponse(
            answer="I drafted a change for review.",
            proposal=Proposal(token=token, summary=f"Create {create.kind}", changes=changes),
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


async def apply(body: ApplyInput, ctx: StudioContext, db: AsyncSession) -> ChatResponse:
    ctx.require(Capability.CLIENTS_READ)
    ctx.require(Capability.CLIENTS_WRITE)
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
        # Use the audit row's primary key to claim the proposal in the same transaction as creation.
        claimed = await db.scalar(
            insert(AuditLog)
            .values(
                id=proposal_id,
                studio_id=ctx.studio_id,
                actor_user_id=ctx.user.id,
                action="assistant.creation_confirmed",
                entity_type="assistant_proposal",
                data={"kind": create.kind},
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
        await crm.save_task(db, ctx, crm.TaskIn(title=create.name, priority=create.priority, remind=False))
        return ChatResponse(answer="The task was created.")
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
