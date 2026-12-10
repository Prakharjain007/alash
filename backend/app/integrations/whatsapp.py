"""WhatsApp Business Cloud API (template messages). Console provider in development.

Business-initiated messages must use pre-approved templates; each template here maps to one
registered in WhatsApp Manager with the same name and body parameters (in order). Every send is
billed by Meta, so add a template only for a message that has no free channel (in-app, email).
"""

from typing import Protocol

import httpx
import structlog

from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailableError
from app.integrations.messaging import OutboxMessage, _remember

log = structlog.get_logger(__name__)

# template name -> human-readable body used by the console provider and docs
TEMPLATES: dict[str, str] = {
    # Email only (studio alerts); not sent on WhatsApp.
    "drive_full": (
        "{0}: the Google Drive {1} is full. {2} new photos are kept safely in Studio Slate and will be "
        "saved to Drive as soon as there is room. Free up space, buy more Google storage, or connect "
        "another Google account: {3}"
    ),
    "drive_reconnect": (
        "{0}: Studio Slate can no longer save originals to {1} because access was removed. New photos "
        "are kept safely until you reconnect Drive: {2}"
    ),
    "selection_reminder": "Hi {0}, a reminder to finish choosing your album photos from {1}: {2}",
    "guest_photos": "Hi {0}, here are your photos from {1}: {2}",
    "guest_code": "Your {0} sign-in code is {1}",
    "new_lead": "New enquiry for {0} from {1} ({2}). {3} See all enquiries: {4}",
    # Only when the studio turns on automatic payment reminders (capped per month, billing.reminders).
    "payment_reminder": (
        "Hi {0}, a gentle reminder from {1}: {2} for {3} is due {4}. See your plan and pay: {5}"
    ),
}


class WhatsAppSender(Protocol):
    async def send_template(self, *, to: str, template: str, params: list[str]) -> None: ...


class ConsoleWhatsApp:
    async def send_template(self, *, to: str, template: str, params: list[str]) -> None:
        body = TEMPLATES.get(template, template).format(*params)
        _remember(OutboxMessage("whatsapp", to, template, body))
        log.info("whatsapp_console", template=template, to_suffix=to[-4:])


class CloudWhatsApp:
    def __init__(self, settings: Settings) -> None:
        assert settings.whatsapp_token is not None and settings.whatsapp_phone_number_id
        self._token = settings.whatsapp_token.get_secret_value()
        self._url = f"https://graph.facebook.com/v21.0/{settings.whatsapp_phone_number_id}/messages"
        self._lang = settings.whatsapp_language
        self._timeout = settings.http_timeout_seconds

    @classmethod
    def for_number(cls, phone_number_id: str, token: str, language: str) -> CloudWhatsApp:
        """A studio's own WhatsApp Business number (their token, their Meta bill)."""
        sender = cls.__new__(cls)
        sender._token = token
        sender._url = f"https://graph.facebook.com/v21.0/{phone_number_id}/messages"
        sender._lang = language
        sender._timeout = get_settings().http_timeout_seconds
        return sender

    async def send_template(self, *, to: str, template: str, params: list[str]) -> None:
        payload = {
            "messaging_product": "whatsapp",
            "to": to.lstrip("+"),
            "type": "template",
            "template": {
                "name": template,
                "language": {"code": self._lang},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}],
            },
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                self._url, json=payload, headers={"Authorization": f"Bearer {self._token}"}
            )
        if response.status_code >= 400:
            log.error("whatsapp_send_failed", status=response.status_code, template=template)
            raise ServiceUnavailableError("WhatsApp message couldn't be sent.")


class OffWhatsApp:
    """WHATSAPP_PROVIDER=off: nothing is sent. Notifications skip WhatsApp before queueing, so
    reaching this means a guest asked for something only WhatsApp can do."""

    async def send_template(self, *, to: str, template: str, params: list[str]) -> None:
        raise ServiceUnavailableError("WhatsApp isn't available yet.", code="whatsapp_off")


def get_whatsapp() -> WhatsAppSender:
    settings = get_settings()
    if settings.whatsapp_provider == "meta":
        return CloudWhatsApp(settings)
    if settings.whatsapp_provider == "off":
        return OffWhatsApp()
    return ConsoleWhatsApp()
