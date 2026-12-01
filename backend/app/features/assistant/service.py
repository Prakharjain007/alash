"""Assistant orchestration and permission-checked mutations."""

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Capability
from app.features.assistant.context import build_context
from app.features.assistant.provider import draft_response
from app.features.assistant.schemas import ApplyInput, Change, ChatInput, ChatResponse, Edit, Proposal
from app.features.audit import service as audit
from app.features.clients import schemas
from app.features.clients import service as clients
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext


def secret() -> str:
    return get_settings().secret_key.get_secret_value()


def validated_edit(edit: Edit) -> schemas.ClientUpdate:
    try:
        return schemas.ClientUpdate.model_validate({edit.field: edit.value})
    except ValidationError:
        raise ConflictError("The proposed value is invalid.", code="assistant_invalid_value") from None


async def chat(body: ChatInput, ctx: StudioContext, db: AsyncSession) -> ChatResponse:
    settings = get_settings()
    backend = settings.assistant_backend
    if (
        backend == "off"
        or (backend == "anthropic" and not settings.anthropic_api_key)
        or (backend == "sarvam" and not settings.sarvam_api_key)
    ):
        raise ConflictError(
            "The studio assistant needs an enabled AI provider.", code="assistant_unavailable"
        )
    await rate_limit.hit(f"assistant:user:{ctx.user.id}", limit=15, window_seconds=60)
    await rate_limit.hit(
        f"assistant:studio:{ctx.studio_id}", limit=settings.ai_daily_limit, window_seconds=86400
    )
    message = body.message.strip()
    if not message:
        return ChatResponse(answer="Enter a question or describe the change you want.")
    context = await build_context(db, ctx, message)
    allow_edit = ctx.can(Capability.CLIENTS_READ) and ctx.can(Capability.CLIENTS_WRITE)
    # Return the read transaction and DB connection before waiting on the provider.
    await db.commit()
    draft = await draft_response(message, context, allow_edit, body.language)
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
        answer=draft.answer,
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
        or payload.get("kind") != "assistant.client_edit"
        or payload.get("studio") != str(ctx.studio_id)
        or payload.get("user") != str(ctx.user.id)
    ):
        raise NotFoundError("This proposal is invalid or has expired.")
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
