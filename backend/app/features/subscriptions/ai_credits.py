"""AI credits: one credit is one model call (assistant chat, AI search, Fill with AI).

Answers that need no model (database lookups, counts, refusals) are free. A studio first spends
its plan's monthly credits (the `ai_fill_per_month` limit, counted per calendar month in the
studio's time zone, IST for Indian studios), then its non-expiring add-on balance. A call that
times out or fails without an answer gives its credit back.

Use it as:

    async with ai_credits.answering(ctx):      # once per request, around the whole answer
        ...
        await ai_credits.spend(ctx)            # right before the model is called
        try:
            result = await call_the_model()
        except (TimeoutError, ServiceUnavailableError):
            await ai_credits.refund()          # when the error is swallowed into a fallback answer
            ...

An error that escapes `answering` refunds by itself. `answering` also lets one user have only one
model answer in flight at a time (per API process), so a double-tap or a stuck client can't pile
up calls; that's a guard, not a rate limit, and it never shows a count.

Charges are committed in their own short transaction, so a credit is never lost or double-spent
when the request's own transaction rolls back, and spending twice or refunding twice in one
request does nothing more.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AiCreditsExhaustedError, ConflictError, ServiceUnavailableError
from app.database.session import session_factory
from app.features.subscriptions import entitlements
from app.features.subscriptions.entitlements import Feature, Limit

if TYPE_CHECKING:
    from app.features.studios.dependencies import StudioContext

METRIC = Limit.AI_FILL_PER_MONTH.value
# Errors that mean the model gave no answer: the credit goes back.
FAILED = (TimeoutError, ServiceUnavailableError)


@dataclass
class Charge:
    studio_id: uuid.UUID
    source: str  # "monthly" | "addon"
    period: str
    refunded: bool = False


@dataclass
class _Request:
    ctx: StudioContext
    charge: Charge | None = None


_current: ContextVar[_Request | None] = ContextVar("ai_credit_request", default=None)
_in_flight: set[uuid.UUID] = set()


def _zone(timezone: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(timezone or "Asia/Kolkata")
    except Exception:
        return ZoneInfo("Asia/Kolkata")


def resets_on(timezone: str | None, now: datetime | None = None) -> date:
    """The first day of next month in the studio's time zone, when monthly credits start again."""
    local = (now or datetime.now(_zone(timezone))).astimezone(_zone(timezone))
    return date(local.year + (local.month == 12), local.month % 12 + 1, 1)


async def _addon_balance(db: AsyncSession, studio_id: uuid.UUID) -> int:
    from app.features.subscriptions.models import Subscription

    value = await db.scalar(select(Subscription.ai_addon_credits).where(Subscription.studio_id == studio_id))
    return int(value or 0)


async def _addon_pack(db: AsyncSession) -> dict[str, Any] | None:
    from app.features.subscriptions.models import AiPack
    from app.features.subscriptions.service import pack_out

    pack = await db.scalar(
        select(AiPack)
        .where(AiPack.kind == "assistant", AiPack.is_public.is_(True))
        .order_by(AiPack.events)
        .limit(1)
    )
    return pack_out(pack).model_dump(mode="json") if pack is not None else None


async def status(db: AsyncSession, studio_id: uuid.UUID, timezone: str | None) -> dict[str, Any]:
    """Credits used this month, the monthly allowance (None = unlimited), the add-on balance, the
    reset date and what the studio can do when they run out."""
    allowed = await entitlements.allowance(db, studio_id, Limit.AI_FILL_PER_MONTH)
    can_buy = await entitlements.has(db, studio_id, Feature.AI_CREDIT_ADDON)
    upgrade = await entitlements._upgrade_to(
        db,
        studio_id,
        lambda p: (p.limits or {}).get(METRIC) is None or int((p.limits or {})[METRIC]) > (allowed or 0),
    )
    return {
        "used": await entitlements.monthly_used(db, studio_id, timezone, Limit.AI_FILL_PER_MONTH),
        "monthly_limit": allowed,
        "addon_balance": await _addon_balance(db, studio_id),
        "resets_on": resets_on(timezone).isoformat(),
        "can_buy_addon": can_buy,
        "addon_pack": await _addon_pack(db) if can_buy else None,
        "upgrade_to": upgrade,
    }


async def charge(studio_id: uuid.UUID, timezone: str | None) -> Charge:
    """Takes one credit: a monthly one while any are left, then an add-on one. Raises
    `ai_credits_exhausted` when there are none. Commits on its own."""
    period = entitlements.period(timezone)
    async with session_factory()() as db:
        allowed = await entitlements.allowance(db, studio_id, Limit.AI_FILL_PER_MONTH)
        if allowed is None or allowed > 0:
            # One statement, so two requests at once can't both take the last monthly credit.
            took = await db.scalar(
                text(
                    "INSERT INTO usage_counters (studio_id, metric, period, used) VALUES (:s, :m, :p, 1)"
                    " ON CONFLICT (studio_id, metric, period) DO UPDATE SET used = usage_counters.used + 1"
                    " WHERE CAST(:allowed AS integer) IS NULL OR usage_counters.used < :allowed"
                    " RETURNING used"
                ),
                {"s": studio_id, "m": METRIC, "p": period, "allowed": allowed},
            )
            if took is not None:
                await db.commit()
                return Charge(studio_id, "monthly", period)
        took = await db.scalar(
            text(
                "UPDATE subscriptions SET ai_addon_credits = ai_addon_credits - 1"
                " WHERE studio_id = :s AND ai_addon_credits > 0 RETURNING ai_addon_credits"
            ),
            {"s": studio_id},
        )
        if took is not None:
            await db.commit()
            return Charge(studio_id, "addon", period)
        info = await status(db, studio_id, timezone)
    resets = date.fromisoformat(info["resets_on"])
    hint = (
        "Add more AI credits on the Plan page"
        if info["addon_pack"]
        else f"Upgrade to {info['upgrade_to']['name']} for more"
        if info["upgrade_to"]
        else "Ask us for more"
    )
    raise AiCreditsExhaustedError(
        f"You've used this month's AI credits. They start again on {resets.day} {resets:%b}. {hint}.",
        details={
            "resets_on": info["resets_on"],
            "monthly_limit": info["monthly_limit"],
            "used": info["used"],
            "addon_pack": info["addon_pack"],
            "upgrade_to": info["upgrade_to"],
        },
    )


async def give_back(c: Charge) -> None:
    """Returns a charge's credit (once)."""
    if c.refunded:
        return
    c.refunded = True
    async with session_factory()() as db:
        if c.source == "monthly":
            await db.execute(
                text(
                    "UPDATE usage_counters SET used = GREATEST(used - 1, 0)"
                    " WHERE studio_id = :s AND metric = :m AND period = :p"
                ),
                {"s": c.studio_id, "m": METRIC, "p": c.period},
            )
        else:
            await db.execute(
                text("UPDATE subscriptions SET ai_addon_credits = ai_addon_credits + 1 WHERE studio_id = :s"),
                {"s": c.studio_id},
            )
        await db.commit()


@asynccontextmanager
async def answering(ctx: StudioContext) -> AsyncIterator[None]:
    """One request that may call the model. Nested uses (an assistant answer that hands over to a
    record answer) share the outer request and its single credit."""
    if _current.get() is not None:
        yield
        return
    user_id = ctx.user.id
    if user_id in _in_flight:
        raise ConflictError("Still working on your last question.", code="assistant_busy")
    _in_flight.add(user_id)
    request = _Request(ctx)
    token = _current.set(request)
    try:
        yield
    except FAILED:
        if request.charge is not None:
            await give_back(request.charge)
        raise
    finally:
        _current.reset(token)
        _in_flight.discard(user_id)


async def spend(ctx: StudioContext) -> None:
    """Charges this request's credit, once, right before a model call."""
    request = _current.get()
    if request is None:  # a caller outside `answering` (background jobs): charge, no refunds
        await charge(ctx.studio_id, ctx.studio.timezone)
        return
    if request.charge is None:
        request.charge = await charge(ctx.studio_id, ctx.studio.timezone)


async def refund() -> None:
    """Gives this request's credit back, after a model failure that was turned into a fallback."""
    request = _current.get()
    if request is not None and request.charge is not None:
        await give_back(request.charge)
