import uuid
from datetime import UTC, datetime

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, UnprocessableError
from app.core.permissions import Capability, Role
from app.core.region import region_of
from app.features.audit import service as audit
from app.features.auth.service import SessionContext
from app.features.studios import schemas
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus, Studio
from app.integrations.storage import get_storage, sniff_image

LOGO_MAX_BYTES = 2_097_152
_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


async def create_studio(db: AsyncSession, ctx: SessionContext, data: schemas.StudioCreate) -> Studio:
    region = region_of(data.country)
    studio = Studio(
        name=data.name,
        created_by=ctx.user.id,
        solo_mode=True,
        country=region.country,
        timezone=region.default_timezone,
    )
    db.add(studio)
    await db.flush()
    db.add(Membership(studio_id=studio.id, user_id=ctx.user.id, role=Role.OWNER))
    from app.features.packages.service import add_starter_packages

    add_starter_packages(db, studio.id)
    ctx.session.active_studio_id = studio.id
    audit.record(
        db,
        "studio.created",
        actor_user_id=ctx.user.id,
        studio_id=studio.id,
        entity_type="studio",
        entity_id=studio.id,
    )
    await db.commit()
    return studio


async def list_my_studios(db: AsyncSession, user_id: uuid.UUID) -> list[schemas.MyStudioOut]:
    rows = await db.execute(
        select(Studio.id, Studio.name, Membership.role)
        .join(Membership, Membership.studio_id == Studio.id)
        .where(Membership.user_id == user_id, Membership.status == MembershipStatus.ACTIVE)
        .order_by(Studio.name)
    )
    return [schemas.MyStudioOut(id=r.id, name=r.name, role=Role(r.role)) for r in rows]


async def _check_white_label_allowed(db: AsyncSession, studio: Studio) -> None:
    from app.features.subscriptions import service as plans
    from app.features.subscriptions.models import Plan

    sub = await plans.ensure(db, studio)
    plan = await db.get_one(Plan, sub.plan_id)
    if not plan.white_label:
        raise ForbiddenError("White label isn't part of your plan. Upgrade to turn it on.", code="plan_limit")


def to_out(studio: Studio) -> schemas.StudioOut:
    logo_url = get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None
    return schemas.StudioOut(
        id=studio.id,
        name=studio.name,
        logo_url=logo_url,
        brand_color=studio.brand_color,
        phone=studio.phone,
        email=studio.email,
        address=studio.address,
        city=studio.city,
        website=studio.website,
        instagram=studio.instagram,
        google_review_url=studio.google_review_url,
        facebook=studio.facebook,
        youtube=studio.youtube,
        whatsapp=studio.whatsapp,
        lead_whatsapp_alerts=studio.lead_whatsapp_alerts,
        solo_mode=studio.solo_mode,
        white_label=studio.white_label,
        other_links=[schemas.OtherLinkOut(**x) for x in studio.other_links or []],
        country=region_of(studio.country).country,
        currency=region_of(studio.country).currency,
        timezone=studio.timezone,
        onboarding_completed=studio.onboarding_completed_at is not None,
        created_at=studio.created_at,
        message_templates=studio.message_templates or {},
        booking_reminders=schemas.BookingReminderSettings.model_validate(studio.booking_reminders or {}),
    )


async def update_studio(db: AsyncSession, ctx: StudioContext, data: schemas.StudioUpdate) -> Studio:
    ctx.require(Capability.STUDIO_MANAGE)
    changes = data.model_dump(exclude_unset=True, mode="json")
    country = changes.pop("country", None)
    if country and country != ctx.studio.country:
        if await _has_money(db, ctx.studio_id):
            raise ConflictError(
                "The country sets the studio's currency, so it can't change once bookings, payments, "
                "invoices, expenses or priced packages exist.",
                code="country_locked",
            )
        ctx.studio.country = country
        if not changes.get("timezone"):
            ctx.studio.timezone = region_of(country).default_timezone
        changes["country"] = country
    for field, value in changes.items():
        if field == "country":
            continue
        if field == "white_label" and value:
            await _check_white_label_allowed(db, ctx.studio)
        if (
            field
            in (
                "lead_whatsapp_alerts",
                "solo_mode",
                "timezone",
                "message_templates",
                "white_label",
                "booking_reminders",
            )
            and value is None
        ):
            continue  # leaving it out (or null) keeps it as it is
        setattr(ctx.studio, field, value)
    audit.record(
        db,
        "studio.updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"fields": sorted(changes)},
    )
    await db.commit()
    await db.refresh(ctx.studio)
    return ctx.studio


def logo_upload(ctx: StudioContext, data: schemas.LogoUploadRequest) -> schemas.LogoUploadOut:
    ctx.require(Capability.STUDIO_MANAGE)
    key = f"studios/{ctx.studio_id}/logo/{uuid.uuid4().hex}.{_EXT[data.content_type]}"
    signed = get_storage().presign_upload(key, data.content_type, LOGO_MAX_BYTES)
    return schemas.LogoUploadOut(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def confirm_logo(db: AsyncSession, ctx: StudioContext, key: str) -> Studio:
    """Checks the upload is a small image under this studio's prefix, then saves it."""
    ctx.require(Capability.STUDIO_MANAGE)
    if not key.startswith(f"studios/{ctx.studio_id}/logo/"):
        raise UnprocessableError("Upload not found.", code="invalid_upload")
    storage = get_storage()
    info = await storage.head(key)
    if info is None:
        raise UnprocessableError("Upload not found. Please upload the file again.", code="invalid_upload")
    if info.size > LOGO_MAX_BYTES or sniff_image(await storage.read_prefix(key, 16)) is None:
        await storage.delete(key)
        raise UnprocessableError(
            "The logo must be a PNG, JPEG or WebP image under 2 MB.", code="invalid_image"
        )
    old_key = ctx.studio.logo_key
    ctx.studio.logo_key = key
    audit.record(
        db,
        "studio.logo_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    if old_key and old_key != key:
        await storage.delete(old_key)
    await db.refresh(ctx.studio)
    return ctx.studio


async def complete_onboarding(db: AsyncSession, ctx: StudioContext) -> Studio:
    ctx.require(Capability.STUDIO_MANAGE)
    if ctx.studio.onboarding_completed_at is None:
        ctx.studio.onboarding_completed_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(ctx.studio)
    return ctx.studio


async def _has_money(db: AsyncSession, studio_id: uuid.UUID) -> bool:
    """Anything stored in the studio's currency: changing country would change what it means."""
    from app.features.billing.models import Expense, Invoice, Payment
    from app.features.bookings.models import Order
    from app.features.crew.models import CrewMember
    from app.features.packages.models import StudioPackage

    checks = [
        exists().where(Order.studio_id == studio_id),
        exists().where(Invoice.studio_id == studio_id),
        exists().where(Payment.studio_id == studio_id),
        exists().where(Expense.studio_id == studio_id),
        exists().where(StudioPackage.studio_id == studio_id, StudioPackage.price_paise > 0),
        exists().where(CrewMember.studio_id == studio_id, CrewMember.daily_rate_paise > 0),
    ]
    for check in checks:
        if await db.scalar(select(check)):
            return True
    return False
