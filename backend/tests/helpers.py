"""Seed helpers that drive the real API, so tests exercise the same paths users do."""

import contextlib
import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from app.integrations import messaging
from tests.conftest import Api, ClientFactory

PASSWORD = "correct-horse-battery"


def last_message(to: str) -> messaging.OutboxMessage:
    for message in reversed(messaging.OUTBOX):
        if message.to == to:
            return message
    raise AssertionError(f"no message sent to {to}")


def token_from(message: messaging.OutboxMessage) -> str:
    match = re.search(r"(?:token=|signup=|/invite/)([A-Za-z0-9_\-]{20,})", message.body)
    assert match, message.body
    return match.group(1)


def otp_from(message: messaging.OutboxMessage) -> str:
    match = re.search(r"\b(\d{6})\b", message.body)
    assert match
    return match.group(1)


async def register(client: Api, email: str, name: str = "Test User") -> dict[str, Any]:
    """Signs up the way people do: the form, then the emailed link (which signs `client` in)."""
    response = await client.post(
        "/api/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": name}
    )
    assert response.status_code == 202, response.text
    confirmed = await client.post(
        "/api/v1/auth/register/confirm", json={"token": token_from(last_message(email.lower()))}
    )
    assert confirmed.status_code == 200, confirmed.text
    return dict(confirmed.json()["me"])


async def create_studio(client: Api, name: str = "Lens & Light Studio") -> dict[str, Any]:
    response = await client.post("/api/v1/studios", json={"name": name})
    assert response.status_code == 201, response.text
    return dict(response.json())


@dataclass
class StudioUsers:
    owner: Api
    staff: Api
    staff_membership_id: str


async def owner_with_studio(
    make_client: ClientFactory,
    email: str = "owner@example.com",
    studio: str = "Lens & Light Studio",
) -> Api:
    owner = await make_client()
    await register(owner, email, "Rohit Owner")
    await create_studio(owner, studio)
    return owner


async def add_member(
    owner: Api, make_client: ClientFactory, email: str, role: str, name: str
) -> tuple[Api, str]:
    response = await owner.post("/api/v1/team/invitations", json={"email": email, "role": role})
    assert response.status_code == 201, response.text
    token = token_from(last_message(email))
    member = await make_client()
    await register(member, email, name)
    accepted = await member.post(f"/api/v1/invitations/{token}/accept")
    assert accepted.status_code == 200, accepted.text
    members = (await owner.get("/api/v1/team/members")).json()
    membership_id = next(m["id"] for m in members if m["email"] == email)
    return member, membership_id


async def create_client_record(owner: Api, name: str = "Priya Sharma") -> str:
    response = await owner.post("/api/v1/clients", json={"full_name": name, "phone": "9812345678"})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def create_crew(owner: Api, name: str = "Aman Candid", role: str = "Candid photographer") -> str:
    response = await owner.post(
        "/api/v1/crew",
        json={"name": name, "role": role, "phone": "+919800000001", "daily_rate_paise": 800000},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def booking_payload(client_id: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "client_id": client_id,
        "title": "Priya & Arjun wedding",
        "package_name": "Gold",
        "total_amount_paise": 25000000,
        "advance_paise": 5000000,
        "contacts": [{"name": "Rahul Sharma", "phone": "+919811111111", "relation": "Bride's brother"}],
        "functions": [
            {
                "name": "Haldi",
                "event_date": "2026-12-10",
                "start_time": "10:00",
                "end_time": "13:00",
                "venue": "Sharma residence",
            },
            {
                "name": "Wedding",
                "event_date": "2026-12-12",
                "start_time": "19:00",
                "venue": "Taj Palace",
            },
        ],
    }
    payload.update(overrides)
    return payload


async def manual_invoicing(owner: Any) -> None:
    """Turns off automatic invoices, for tests of invoices made by hand."""
    res = await owner.put("/api/v1/billing/settings", json={"auto_invoice_on_booking": False})
    assert res.status_code == 200, res.text


async def pass_admin_mfa(api: Api) -> str:
    """Sets up an authenticator app for a platform admin and passes the step; returns the secret."""
    from app.core import totp

    setup = (await api.post("/api/v1/auth/mfa/setup")).json()
    confirmed = await api.post("/api/v1/auth/mfa/confirm", json={"code": totp.code_at(setup["secret"])})
    assert confirmed.status_code == 204, confirmed.text
    return str(setup["secret"])


async def make_paying(studio_id: str, plan_code: str = "premium") -> None:
    """Puts the studio on an active paid plan (white label only applies there, never on a trial).
    The seeded plans carry no price, so one is set if missing (a paid plan has a price)."""
    from sqlalchemy import select

    from app.database.session import session_factory
    from app.features.studios.models import Studio
    from app.features.subscriptions import service as plans
    from app.features.subscriptions.models import Plan

    async with session_factory()() as db:
        studio = await db.get_one(Studio, uuid.UUID(studio_id))
        sub = await plans.ensure(db, studio)
        plan = await db.scalar(select(Plan).where(Plan.code == plan_code))
        assert plan is not None
        if plan_code != "free" and not plan.price_paise:
            plan.price_paise = 100_00
        sub.plan_id = plan.id
        sub.status = "active"
        await db.commit()


@contextlib.asynccontextmanager
async def plan_entitlements(
    code: str | None = None,
    *,
    features: dict[str, bool] | None = None,
    limits: dict[str, int | None] | None = None,
) -> AsyncIterator[None]:
    """Changes the seeded plans' features or limits (every plan when code is None) and puts them
    back afterwards: plans are catalogue rows shared by every test."""
    from sqlalchemy import select

    from app.database.session import session_factory
    from app.features.subscriptions.models import Plan

    async with session_factory()() as db:
        rows = list(await db.scalars(select(Plan) if code is None else select(Plan).where(Plan.code == code)))
        before = {p.id: (dict(p.features or {}), dict(p.limits or {})) for p in rows}
        for p in rows:
            p.features = {**(p.features or {}), **(features or {})}
            p.limits = {**(p.limits or {}), **(limits or {})}
        await db.commit()
    try:
        yield
    finally:
        async with session_factory()() as db:
            for plan_id, (f, lim) in before.items():
                p = await db.get_one(Plan, plan_id)
                p.features, p.limits = f, lim
            await db.commit()
