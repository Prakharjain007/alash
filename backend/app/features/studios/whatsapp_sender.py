"""The studio's own WhatsApp Business number: when connected, the WhatsApp messages Studio Slate
sends for this studio (reminders, guest photo links, lead alerts) come from the studio's number
instead of ours. Meta bills the studio directly. The access token is stored encrypted and is never
returned by the API."""

from datetime import UTC, datetime
from typing import Annotated

import httpx
import structlog
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto
from app.core.config import get_settings
from app.core.errors import UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.whatsapp import TEMPLATES, CloudWhatsApp, WhatsAppSender

log = structlog.get_logger(__name__)


class WhatsAppSenderIn(BaseModel):
    phone_number_id: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6,25}$")]
    access_token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=1000)]
    language: Annotated[str, StringConstraints(pattern=r"^[a-z]{2}(_[A-Z]{2})?$")] = "en"


class TemplateInfo(BaseModel):
    name: str
    body: str


class WhatsAppSenderOut(BaseModel):
    connected: bool
    display_phone: str | None = None
    phone_number_id: str | None = None
    language: str | None = None
    connected_at: datetime | None = None
    templates: list[TemplateInfo] = Field(
        default_factory=list, description="Create these in WhatsApp Manager with the same names and wording"
    )


# Templates a studio number sends (the studio-alert ones stay on email).
STUDIO_TEMPLATES = ("selection_reminder", "guest_photos", "guest_code", "new_lead")


def _templates() -> list[TemplateInfo]:
    return [TemplateInfo(name=n, body=TEMPLATES[n]) for n in STUDIO_TEMPLATES]


def status(studio: Studio) -> WhatsAppSenderOut:
    cfg = studio.whatsapp_sender or {}
    if not cfg.get("phone_number_id"):
        return WhatsAppSenderOut(connected=False, templates=_templates())
    connected_at = cfg.get("connected_at")
    return WhatsAppSenderOut(
        connected=True,
        display_phone=str(cfg["display_phone"]) if cfg.get("display_phone") else None,
        phone_number_id=str(cfg["phone_number_id"]),
        language=str(cfg.get("language") or "en"),
        connected_at=datetime.fromisoformat(str(connected_at)) if connected_at else None,
        templates=_templates(),
    )


async def get_sender(ctx: StudioContext) -> WhatsAppSenderOut:
    ctx.require(Capability.STUDIO_MANAGE)
    return status(ctx.studio)


async def _verify(phone_number_id: str, token: str) -> str | None:
    """Asks Meta for the number behind the ID; the display number, or an error for the studio."""
    if get_settings().whatsapp_provider != "meta":
        return None  # development: nothing to call
    try:
        async with httpx.AsyncClient(timeout=get_settings().http_timeout_seconds) as client:
            r = await client.get(
                f"https://graph.facebook.com/v21.0/{phone_number_id}",
                params={"fields": "display_phone_number,verified_name"},
                headers={"Authorization": f"Bearer {token}"},
            )
    except httpx.HTTPError as exc:
        raise UnprocessableError("Couldn't reach WhatsApp. Try again.", code="whatsapp_unreachable") from exc
    if r.status_code >= 400:
        raise UnprocessableError(
            "WhatsApp didn't accept that phone number ID and token. Check both in Meta Business settings.",
            code="whatsapp_rejected",
        )
    return str(r.json().get("display_phone_number") or "") or None


async def connect(db: AsyncSession, ctx: StudioContext, data: WhatsAppSenderIn) -> WhatsAppSenderOut:
    ctx.require(Capability.STUDIO_MANAGE)
    display = await _verify(data.phone_number_id, data.access_token)
    ctx.studio.whatsapp_sender = {
        "phone_number_id": data.phone_number_id,
        "token": crypto.encrypt(data.access_token),
        "language": data.language,
        "display_phone": display,
        "connected_at": datetime.now(UTC).isoformat(),
    }
    audit.record(
        db,
        "studio.whatsapp_connected",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return status(ctx.studio)


async def disconnect(db: AsyncSession, ctx: StudioContext) -> WhatsAppSenderOut:
    ctx.require(Capability.STUDIO_MANAGE)
    ctx.studio.whatsapp_sender = None
    audit.record(
        db,
        "studio.whatsapp_disconnected",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return status(ctx.studio)


def sender_for(studio: Studio | None) -> WhatsAppSender | None:
    """The studio's own sender when connected (and we're really sending), else None for ours."""
    if studio is None or get_settings().whatsapp_provider != "meta":
        return None
    cfg = studio.whatsapp_sender or {}
    token = crypto.decrypt(str(cfg.get("token") or ""))
    if not (cfg.get("phone_number_id") and token):
        return None
    return CloudWhatsApp.for_number(str(cfg["phone_number_id"]), token, str(cfg.get("language") or "en"))
