"""Plan entitlements: which features a studio's plan includes and its count-based limits.

The values live on each plan row (`plans.features`, `plans.limits`), are edited in /admin and
seeded by migration; nothing here says which plan gets what. This module only names the keys,
reads the studio's plan (plus add-ons bought on top) and refuses with stable error codes:
`plan_feature_locked` (403) and `plan_limit_reached` (409). Both carry the cheapest public plan
that would allow the action, for the upgrade prompt.

A missing feature key means "not included"; a missing limit key or null means "unlimited".
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import PlanFeatureLockedError, PlanLimitReachedError


class Feature(StrEnum):
    DOCUMENT_BUILDER = "document_builder"  # own quotation/invoice designs (standard ones are on every plan)
    WEB_QUOTE = "web_quote"
    ENQUIRY_FOLLOWUPS = "enquiry_followups"
    AUTO_PAYMENT_REMINDERS = "auto_payment_reminders"  # drafts sent from the studio's WhatsApp stay free
    AUTO_SELECTION_REMINDERS = "auto_selection_reminders"
    FINANCE_REPORTS = "finance_reports"  # GST report, export for the CA, credit notes
    TEAM_LOGINS = "team_logins"  # invite anyone at all (Free is owner only)
    TEAM_ROLES = "team_roles"  # roles beyond owner and manager
    CREW_POST_ROLES = "crew_post_roles"  # crew manager and post manager roles (when built)
    CREW_PAYOUTS = "crew_payouts"
    COST_SHEET = "cost_sheet"  # booking cost sheet (when built)
    DESKTOP_APP = "desktop_app"  # Windows cull app: AI culling and upload to Drive
    DESKTOP_AI_EDIT = "desktop_ai_edit"  # AI Edit and AI Retouch in the desktop app
    WHITE_LABEL = "white_label"  # no Studio Slate name on client pages
    CLIENT_BRANDING = "client_branding"  # studio logo and colours on galleries and the Spotlight page
    AI_CREDIT_ADDON = "ai_credit_addon"  # may buy extra AI credits once the monthly ones run out
    OWN_DOMAIN = "own_domain"  # own domain for client links (when built)


class Limit(StrEnum):
    WEDDINGS_PER_YEAR = "weddings_per_year"  # weddings with galleries (photos are never limited)
    SPOTLIGHT_EVENTS_PER_YEAR = "spotlight_events_per_year"
    WHATSAPP_AUTO_PER_MONTH = "whatsapp_auto_per_month"  # drafts are free and never counted
    AI_FILL_PER_MONTH = "ai_fill_per_month"
    WEB_QUOTES_PER_YEAR = "web_quotes_per_year"  # quotations sent as a web quote (Basic gets a taste)
    AUTO_PAYMENT_REMINDERS_PER_MONTH = "auto_payment_reminders_per_month"  # within whatsapp_auto_per_month


FEATURE_LABELS: dict[Feature, str] = {
    Feature.DOCUMENT_BUILDER: "Quotation and invoice builder",
    Feature.WEB_QUOTE: "Web quote",
    Feature.ENQUIRY_FOLLOWUPS: "Follow-up tasks on enquiries",
    Feature.AUTO_PAYMENT_REMINDERS: "Automatic payment reminders",
    Feature.AUTO_SELECTION_REMINDERS: "Automatic selection reminders",
    Feature.FINANCE_REPORTS: "GST report, credit notes and CA export",
    Feature.TEAM_LOGINS: "Team logins",
    Feature.TEAM_ROLES: "Photographer, editor and other team roles",
    Feature.CREW_POST_ROLES: "Crew manager and post manager roles",
    Feature.CREW_PAYOUTS: "Crew payouts",
    Feature.COST_SHEET: "Booking cost sheet",
    Feature.DESKTOP_APP: "Desktop app",
    Feature.DESKTOP_AI_EDIT: "AI Edit and AI Retouch",
    Feature.WHITE_LABEL: "No Studio Slate name on client pages",
    Feature.CLIENT_BRANDING: "Your logo and colours on galleries and Spotlight",
    Feature.AI_CREDIT_ADDON: "Extra AI credits to buy",
    Feature.OWN_DOMAIN: "Your own domain",
}

LIMIT_LABELS: dict[Limit, str] = {
    Limit.WEDDINGS_PER_YEAR: "Weddings with galleries a year",
    Limit.SPOTLIGHT_EVENTS_PER_YEAR: "Spotlight events a year",
    Limit.WHATSAPP_AUTO_PER_MONTH: "Automatic WhatsApp messages a month",
    Limit.AI_FILL_PER_MONTH: "AI credits a month",
    Limit.WEB_QUOTES_PER_YEAR: "Web quotes a year",
    Limit.AUTO_PAYMENT_REMINDERS_PER_MONTH: "Automatic payment reminders a month",
}

# Plan features that aren't built yet: shown as "coming soon" wherever plans are listed and never
# offered as included at checkout, whatever a plan's switch says.
COMING_SOON: frozenset[Feature] = frozenset(
    {Feature.CREW_POST_ROLES, Feature.COST_SHEET, Feature.OWN_DOMAIN}
)

MONTHLY: frozenset[Limit] = frozenset(
    {Limit.WHATSAPP_AUTO_PER_MONTH, Limit.AI_FILL_PER_MONTH, Limit.AUTO_PAYMENT_REMINDERS_PER_MONTH}
)


def clean_features(raw: dict[str, Any] | None) -> dict[str, bool]:
    return {f.value: bool((raw or {}).get(f.value, False)) for f in Feature}


def clean_limits(raw: dict[str, Any] | None) -> dict[str, int | None]:
    out: dict[str, int | None] = {}
    for key in Limit:
        value = (raw or {}).get(key.value)
        out[key.value] = None if value is None else max(0, int(value))
    return out


# --- reading the studio's plan --------------------------------------------------------------


async def _current(db: AsyncSession, studio_id: uuid.UUID) -> tuple[Any, list[str]]:
    """The studio's plan and add-ons, read-only (no subscription is made). A studio without a
    subscription row yet gets the plan its trial will start on."""
    from app.features.subscriptions.models import Plan, Subscription

    row = (
        await db.execute(
            select(Plan, Subscription.addons)
            .join(Subscription, Subscription.plan_id == Plan.id)
            .where(Subscription.studio_id == studio_id)
            .limit(1)
        )
    ).first()
    if row is not None:
        return row[0], list(row[1] or [])
    return await trial_plan(db), []


async def trial_plan(db: AsyncSession) -> Any:
    """The plan a new studio's trial runs on: TRIAL_PLAN_CODE, else the top public plan."""
    from app.features.subscriptions.models import Plan

    plan = await db.scalar(select(Plan).where(Plan.code == get_settings().trial_plan_code))
    if plan is None:
        plan = await db.scalar(
            select(Plan)
            .where(Plan.is_public.is_(True))
            .order_by(Plan.ai_events_included.desc(), Plan.sort_order.desc())
            .limit(1)
        )
    return plan


async def has(db: AsyncSession, studio_id: uuid.UUID, feature: Feature) -> bool:
    plan, addons = await _current(db, studio_id)
    if feature.value in addons:
        return True
    return bool(plan is not None and (plan.features or {}).get(feature.value, False))


async def allowance(db: AsyncSession, studio_id: uuid.UUID, limit: Limit) -> int | None:
    """The plan's count for a limit; None = unlimited."""
    plan, _ = await _current(db, studio_id)
    if plan is None:
        return None
    value = (plan.limits or {}).get(limit.value)
    return None if value is None else int(value)


async def _upgrade_to(db: AsyncSession, studio_id: uuid.UUID, ok: Any) -> dict[str, str] | None:
    """The first public plan above the studio's own, in display order, for which `ok(plan)` is
    true. Never a lower plan, even if an admin set a lower plan's limit higher."""
    from app.features.subscriptions.models import Plan

    current, _ = await _current(db, studio_id)
    query = select(Plan).where(Plan.is_public.is_(True)).order_by(Plan.sort_order)
    if current is not None:
        query = query.where(Plan.sort_order > current.sort_order)
    for plan in await db.scalars(query):
        if ok(plan):
            return {"code": plan.code, "name": plan.name}
    return None


async def require(db: AsyncSession, studio_id: uuid.UUID, feature: Feature) -> None:
    if await has(db, studio_id, feature):
        return
    upgrade = await _upgrade_to(db, studio_id, lambda p: bool((p.features or {}).get(feature.value)))
    label = FEATURE_LABELS[feature]
    where = f" It's included in {upgrade['name']}." if upgrade else ""
    raise PlanFeatureLockedError(
        f"{label} isn't in your plan.{where}",
        details={"feature": feature.value, "upgrade_to": upgrade},
    )


async def require_room(
    db: AsyncSession, studio_id: uuid.UUID, limit: Limit, used: int, adding: int = 1
) -> None:
    allowed = await allowance(db, studio_id, limit)
    if allowed is None or used + adding <= allowed:
        return

    def roomier(p: Any) -> bool:
        value = (p.limits or {}).get(limit.value)
        return value is None or int(value) > allowed

    upgrade = await _upgrade_to(db, studio_id, roomier)
    where = f" {upgrade['name']} allows more." if upgrade else ""
    raise PlanLimitReachedError(
        f"You've used {used} of {allowed} {LIMIT_LABELS[limit].lower()}.{where}",
        details={"limit": limit.value, "allowed": allowed, "used": used, "upgrade_to": upgrade},
    )


# --- usage -----------------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(UTC)


def period(timezone: str | None, now: datetime | None = None) -> str:
    """The calendar month (YYYY-MM) in the studio's time zone that monthly limits count in."""
    try:
        zone = ZoneInfo(timezone or "UTC")
    except Exception:
        zone = ZoneInfo("UTC")
    return (now or _now()).astimezone(zone).strftime("%Y-%m")


async def monthly_used(
    db: AsyncSession, studio_id: uuid.UUID, timezone: str | None, limit: Limit, now: datetime | None = None
) -> int:
    from app.features.subscriptions.models import UsageCounter

    used = await db.scalar(
        select(UsageCounter.used).where(
            UsageCounter.studio_id == studio_id,
            UsageCounter.metric == limit.value,
            UsageCounter.period == period(timezone, now),
        )
    )
    return int(used or 0)


async def count(
    db: AsyncSession,
    studio_id: uuid.UUID,
    timezone: str | None,
    limit: Limit,
    n: int = 1,
    now: datetime | None = None,
) -> None:
    """Adds n to this month's counter (one atomic upsert; the caller commits)."""
    from app.features.subscriptions.models import UsageCounter

    stmt = pg_insert(UsageCounter).values(
        studio_id=studio_id, metric=limit.value, period=period(timezone, now), used=n
    )
    await db.execute(
        stmt.on_conflict_do_update(
            index_elements=[UsageCounter.studio_id, UsageCounter.metric, UsageCounter.period],
            set_={"used": UsageCounter.used + n},
        )
    )


async def monthly_room(
    db: AsyncSession, studio_id: uuid.UUID, timezone: str | None, limit: Limit, now: datetime | None = None
) -> int | None:
    """How many more this month (None = unlimited)."""
    allowed = await allowance(db, studio_id, limit)
    if allowed is None:
        return None
    return max(0, allowed - await monthly_used(db, studio_id, timezone, limit, now))


async def yearly_used(db: AsyncSession, studio_id: uuid.UUID, limit: Limit) -> int:
    """Weddings published, Spotlight events turned on and web quotes sent in the last 12 months
    (rolling)."""
    from app.features.billing.models import Quotation
    from app.features.gallery.models import Gallery

    since = _now() - timedelta(days=365)
    if limit == Limit.WEB_QUOTES_PER_YEAR:
        quotes = await db.scalar(
            select(func.count())
            .select_from(Quotation)
            .where(Quotation.studio_id == studio_id, Quotation.web_quote_at >= since)
        )
        return int(quotes or 0)
    column = Gallery.first_published_at if limit == Limit.WEDDINGS_PER_YEAR else Gallery.ai_enabled_at
    used = await db.scalar(
        select(func.count()).select_from(Gallery).where(Gallery.studio_id == studio_id, column >= since)
    )
    return int(used or 0)


async def used(db: AsyncSession, studio_id: uuid.UUID, timezone: str | None, limit: Limit) -> int:
    if limit in MONTHLY:
        return await monthly_used(db, studio_id, timezone, limit)
    return await yearly_used(db, studio_id, limit)


async def summary(db: AsyncSession, studio_id: uuid.UUID, timezone: str | None) -> dict[str, Any]:
    """What the studio's plan includes and how much of each limit is used (for the app's locks
    and meters)."""
    plan, addons = await _current(db, studio_id)
    features = clean_features(plan.features if plan is not None else {})
    for key in addons:
        if key in features:
            features[key] = True
    limits = clean_limits(plan.limits if plan is not None else {})
    return {
        "features": sorted(k for k, v in features.items() if v),
        "addons": sorted(k for k in addons if k in features),
        "limits": [
            {"key": key.value, "allowed": limits[key.value], "used": await used(db, studio_id, timezone, key)}
            for key in Limit
        ],
    }
