"""Email and SMS senders.

`console` senders are for development and tests only: they log a redacted line and keep
messages in an in-memory outbox (read by the dev-only outbox endpoint and by tests).
Settings validation forbids console senders in staging and production.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

import httpx
import structlog

from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailableError

log = structlog.get_logger(__name__)


@dataclass
class OutboxMessage:
    channel: str  # "email" | "sms"
    to: str
    subject: str
    body: str
    sent_at: datetime = field(default_factory=lambda: datetime.now(UTC))


OUTBOX: list[OutboxMessage] = []
_OUTBOX_LIMIT = 200


def _remember(message: OutboxMessage) -> None:
    OUTBOX.append(message)
    del OUTBOX[:-_OUTBOX_LIMIT]


class EmailSender(Protocol):
    async def send(self, *, to: str, subject: str, text: str) -> None: ...


class SmsSender(Protocol):
    async def send_otp(self, *, phone: str, code: str) -> None: ...


class ConsoleEmailSender:
    async def send(self, *, to: str, subject: str, text: str) -> None:
        _remember(OutboxMessage("email", to, subject, text))
        log.info("email_console", to_domain=to.rsplit("@", 1)[-1], subject=subject)


class ResendEmailSender:
    """Resend HTTP API: https://resend.com/docs/api-reference/emails/send-email"""

    def __init__(self, settings: Settings) -> None:
        assert settings.resend_api_key is not None
        self._key = settings.resend_api_key.get_secret_value()
        self._from = settings.email_from
        self._timeout = settings.http_timeout_seconds

    async def send(self, *, to: str, subject: str, text: str) -> None:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {self._key}"},
                json={"from": self._from, "to": [to], "subject": subject, "text": text},
            )
        if response.status_code >= 400:
            log.error("email_send_failed", status=response.status_code)
            raise ServiceUnavailableError("We couldn't send the email. Please try again.")


class ConsoleSmsSender:
    async def send_otp(self, *, phone: str, code: str) -> None:
        _remember(OutboxMessage("sms", phone, "OTP", f"Your sign-in code is {code}"))
        log.info("sms_console", to_suffix=phone[-4:])


class OffSmsSender:
    """SMS_PROVIDER=off: no SMS provider yet, so phone sign-in is refused (the UI hides it)."""

    async def send_otp(self, *, phone: str, code: str) -> None:
        raise ServiceUnavailableError(
            "Phone sign-in isn't available yet. Use email or Google.", code="phone_sign_in_off"
        )


class Msg91SmsSender:
    """MSG91 OTP API v5 (template-based, DLT-compliant): POST /api/v5/otp."""

    def __init__(self, settings: Settings) -> None:
        assert settings.msg91_auth_key is not None and settings.msg91_otp_template_id
        self._key = settings.msg91_auth_key.get_secret_value()
        self._template = settings.msg91_otp_template_id
        self._timeout = settings.http_timeout_seconds

    async def send_otp(self, *, phone: str, code: str) -> None:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                "https://control.msg91.com/api/v5/otp",
                headers={"authkey": self._key},
                params={"template_id": self._template, "mobile": phone.lstrip("+"), "otp": code},
            )
        if response.status_code >= 400 or response.json().get("type") == "error":
            log.error("sms_send_failed", status=response.status_code)
            raise ServiceUnavailableError("We couldn't send the code. Please try again.")


class SignedEmailSender:
    """Adds the platform sign-off to every email, whichever provider sends it."""

    def __init__(self, inner: EmailSender, product_name: str) -> None:
        self._inner = inner
        tagline = f"{product_name}: bookings, billing and photo delivery for wedding studios."
        self._signature = "\n\n-- \n" + tagline + "\n"

    async def send(self, *, to: str, subject: str, text: str) -> None:
        await self._inner.send(to=to, subject=subject, text=text.rstrip() + self._signature)


def get_email_sender() -> EmailSender:
    settings = get_settings()
    inner: EmailSender = (
        ResendEmailSender(settings) if settings.email_provider == "resend" else ConsoleEmailSender()
    )
    return SignedEmailSender(inner, settings.product_name)


def get_sms_sender() -> SmsSender:
    settings = get_settings()
    if settings.sms_provider == "msg91":
        return Msg91SmsSender(settings)
    if settings.sms_provider == "off":
        return OffSmsSender()
    return ConsoleSmsSender()
