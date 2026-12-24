"""Quotations (made in the app or uploaded, with versions), rendered documents and share links."""

import asyncio
import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.region import region_of
from app.features.audit import service as audit
from app.features.billing import gst, pdf, schemas
from app.features.billing import service as billing
from app.features.billing import terms as terms_library
from app.features.billing.models import (
    BusinessProfile,
    Invoice,
    InvoiceStatus,
    Payment,
    Quotation,
    QuotationComment,
    QuotationVersion,
    QuoteKind,
    ShareDocument,
    ShareLink,
    TaxMode,
)
from app.features.bookings.models import EventFunction, FunctionCrew, Order
from app.features.clients.models import Client
from app.features.studios.branding import hides_slate
from app.features.studios.dependencies import StudioContext
from app.features.studios.links import social_links
from app.features.studios.models import Studio
from app.integrations.storage import get_storage

log = structlog.get_logger(__name__)

QUOTE_MAX_BYTES = 10 * 1024 * 1024
SHARE_TTL = timedelta(days=365)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Document:
    filename: str
    content: bytes | None = None  # rendered PDF
    redirect_url: str | None = None  # stored PDF (quotations)


# --- quotations -----------------------------------------------------------------------------
#
# A booking has one quotation with numbered versions. A version is either an upload (PDF, JPG,
# PNG) or made in the app (content rendered to PDF on demand). The latest made-in-app version is
# a draft until it is shared: drafts are edited in place and read the booking's functions, dates
# and venues live; sharing freezes them. After that, changes become a new version, and the studio
# is told when the booking changes after the latest version was made.

_UPLOAD_TYPES: dict[str, tuple[QuoteKind, str, tuple[bytes, ...]]] = {
    "application/pdf": (QuoteKind.PDF, "pdf", (b"%PDF-",)),
    "image/jpeg": (QuoteKind.JPEG, "jpg", (b"\xff\xd8\xff",)),
    "image/png": (QuoteKind.PNG, "png", (b"\x89PNG",)),
}
_KIND_BY_EXT = {ext: (kind, magic) for kind, ext, magic in _UPLOAD_TYPES.values()}


def quotation_upload(ctx: StudioContext, data: schemas.QuotationUploadIn) -> schemas.UploadTicket:
    billing.require_manage(ctx)
    _, ext, _ = _UPLOAD_TYPES[data.content_type]
    key = f"studios/{ctx.studio_id}/quotations/{uuid.uuid4().hex}.{ext}"
    signed = get_storage().presign_upload(key, data.content_type, QUOTE_MAX_BYTES)
    return schemas.UploadTicket(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def _verify_upload(ctx: StudioContext, key: str) -> tuple[QuoteKind, int]:
    prefix = f"studios/{ctx.studio_id}/quotations/"
    ext = key.rsplit(".", 1)[-1] if "." in key else ""
    if not key.startswith(prefix) or ext not in _KIND_BY_EXT:
        raise UnprocessableError("Upload not found.", code="invalid_upload")
    kind, magic = _KIND_BY_EXT[ext]
    storage = get_storage()
    info = await storage.head(key)
    if info is None:
        raise UnprocessableError("Upload not found. Please upload the file again.", code="invalid_upload")
    head = await storage.read_prefix(key, 8)
    if info.size > QUOTE_MAX_BYTES or not any(head.startswith(m) for m in magic):
        await storage.delete(key)
        raise UnprocessableError(
            "The quotation must be a PDF, JPG or PNG under 10 MB.", code="invalid_quote_file"
        )
    return kind, info.size


# --- booking details used by quotations


@dataclass
class _Booking:
    order: Order
    functions: list[EventFunction]
    stamp: str


def _time_label(fn: EventFunction) -> str | None:
    if fn.start_time and fn.end_time:
        return f"{fn.start_time:%H:%M} to {fn.end_time:%H:%M}"
    if fn.start_time:
        return f"from {fn.start_time:%H:%M}"
    return None


def _stamp(order: Order, functions: list[EventFunction]) -> str:
    parts = [order.title, order.package_name or ""]
    for fn in functions:
        day = fn.event_date.isoformat() if fn.event_date else ""
        parts += [str(fn.id), fn.name, day, _time_label(fn) or "", fn.venue or ""]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


async def _booking(db: AsyncSession, studio_id: uuid.UUID, order_id: uuid.UUID | None) -> _Booking | None:
    if order_id is None:
        return None
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == studio_id))
    if order is None:
        return None
    functions = list(
        await db.scalars(
            select(EventFunction)
            .where(EventFunction.order_id == order_id)
            .order_by(EventFunction.event_date, EventFunction.position)
        )
    )
    return _Booking(order, functions, _stamp(order, functions))


def _with_booking(content: schemas.QuoteContent, booking: _Booking) -> schemas.QuoteContent:
    """Programs linked to the booking take its current date, time and venue (names and what's
    included stay as the studio wrote them). A function added to the booking is added as a program;
    a program whose function was removed stays (unlinked) if it lists anything, else it goes."""
    now = {fn.id: fn for fn in booking.functions}
    seen: set[uuid.UUID] = set()
    programs: list[schemas.QuoteProgram] = []
    for prog in content.programs:
        fn = now.get(prog.function_id) if prog.function_id else None
        if fn is not None:
            seen.add(fn.id)
            programs.append(
                prog.model_copy(
                    update={
                        "event_date": fn.event_date,
                        "end_date": None,
                        "time_label": _time_label(fn),
                        "venue": fn.venue,
                    }
                )
            )
        elif prog.function_id is None:
            programs.append(prog)
        elif prog.services or prog.note:
            programs.append(prog.model_copy(update={"function_id": None}))
    for fn in booking.functions:
        if fn.id not in seen:
            programs.append(
                schemas.QuoteProgram(
                    function_id=fn.id,
                    name=fn.name,
                    event_date=fn.event_date,
                    time_label=_time_label(fn),
                    venue=fn.venue,
                )
            )
    programs.sort(key=lambda p: (p.event_date is None, p.event_date or date.max))
    return content.model_copy(update={"programs": programs})


def _changes(content: schemas.QuoteContent, booking: _Booking) -> list[str]:
    """What changed in the booking since this content was frozen, in the studio's words."""
    out: list[str] = []
    then = {p.function_id: p for p in content.programs if p.function_id}
    now = {fn.id: fn for fn in booking.functions}
    for fid, fn in now.items():
        old = then.get(fid)
        if old is None:
            out.append(f"{fn.name}" + (f" on {fn.event_date:%d %b}" if fn.event_date else "") + " was added")
            continue
        if old.event_date != fn.event_date:
            out.append(
                f"{fn.name} moved to {fn.event_date:%d %b %Y}"
                if fn.event_date
                else f"{fn.name}'s date is now to be decided"
            )
        if (old.time_label or None) != _time_label(fn):
            out.append(f"{fn.name} time changed")
        if (old.venue or None) != (fn.venue or None):
            out.append(f"{fn.name} venue changed")
    for fid, old in then.items():
        if fid not in now:
            out.append(f"{old.name} was removed")
    return out


def quote_totals(content: schemas.QuoteContent) -> schemas.QuoteTotals:
    """One price for the whole event, less the discount, plus the add-ons the family chose; GST on
    top, inside, or none."""
    add_ons = sum(a.amount_paise for a in content.add_ons if a.included)
    net = content.package_price_paise - content.discount_paise + add_ons
    amounts = gst.line_amounts(1, net, content.gst_rate, content.tax_mode)
    taxable, tax = amounts.taxable_paise, amounts.tax_paise
    total = taxable + tax
    return schemas.QuoteTotals(
        package_paise=content.package_price_paise,
        discount_paise=content.discount_paise,
        add_ons_paise=add_ons,
        taxable_paise=taxable,
        gst_paise=tax,
        total_paise=total,
    )


def quote_problems(content: schemas.QuoteContent) -> list[str]:
    """What a quotation still needs before it can be sent (drafts may be incomplete)."""
    problems: list[str] = []
    if not content.programs:
        problems.append("add at least one program")
    if content.package_price_paise <= 0:
        problems.append("set the package price")
    if any(not p.services for p in content.programs):
        problems.append("list what's included in every program")
    return problems


def _couple(title: str) -> tuple[str | None, str | None]:
    """'Priya & Arjun wedding' -> ('Priya', 'Arjun'); a starting guess the studio can change."""
    head = title.rsplit(" wedding", 1)[0] if title.lower().endswith(" wedding") else title
    for sep in (" & ", " and ", " weds ", " + "):
        if sep in head:
            bride, groom = head.split(sep, 1)
            return bride.strip()[:80] or None, groom.strip()[:80] or None
    return None, None


async def _starting_content(db: AsyncSession, ctx: StudioContext, booking: _Booking) -> schemas.QuoteContent:
    """A first draft from the booking: its functions as programs, the booking's total as the
    package price, and GST set from the letterhead."""
    profile = await billing.default_profile(db, ctx)
    if region_of(ctx.studio.country).gst:
        registered = bool(profile.gstin)
        rate: float = 18 if registered else 0
        mode = TaxMode.EXCLUSIVE if registered else TaxMode.NONE
    else:  # one plain tax, as set on the letterhead (none until the studio sets a rate)
        mode, rate = TaxMode(profile.default_tax_mode), profile.default_gst_rate
        if not rate:
            mode = TaxMode.NONE
    order = booking.order
    # The couple's names from the booking when the studio entered them; else guessed from the title.
    guessed = _couple(order.title)
    bride, groom = order.bride_name or guessed[0], order.groom_name or guessed[1]
    package = None
    if order.package_id:
        from app.features.packages.models import StudioPackage

        package = await db.scalar(
            select(StudioPackage).where(
                StudioPackage.id == order.package_id, StudioPackage.studio_id == ctx.studio_id
            )
        )
    content = schemas.QuoteContent(
        title=f"Quotation for {order.title}",
        bride_name=bride,
        groom_name=groom,
        package_price_paise=order.total_amount_paise or (package.price_paise if package else 0),
        deliverables=package.deliverables if package else [],
        complimentary=package.complimentary if package else [],
        add_ons=package.add_ons if package else [],
        intro=package.description if package else None,
        gst_rate=rate,
        tax_mode=mode,
        valid_until=_now().date() + timedelta(days=profile.quote_valid_days),
    )
    saved_layout = ctx.studio.quote_layout_default
    if saved_layout:
        try:
            content.layout = schemas.QuoteLayout.model_validate(saved_layout)
        except ValueError:  # an old default that no longer fits: start from ours
            log.warning("billing.quote_default_layout_invalid", studio_id=str(ctx.studio_id))
    content = _with_booking(content, booking)
    if package and package.services:
        # What the package includes, at every function that doesn't list anything yet.
        services = [schemas.QuoteService.model_validate(x) for x in package.services]
        content = content.model_copy(
            update={
                "programs": [
                    p if p.services else p.model_copy(update={"services": services}) for p in content.programs
                ]
            }
        )
    return content


def _latest(q: Quotation) -> QuotationVersion:
    return max(q.versions, key=lambda v: v.version)


def _legacy_content(raw: dict[str, Any]) -> dict[str, Any]:
    """Drafts made before the package-style maker (sections with priced items) as programs with
    their items listed, and the item total as the package price."""
    programs, price = [], 0
    for sec in raw.get("sections", []):
        items = sec.get("items", [])
        price += sum(int(i.get("quantity", 1)) * int(i.get("unit_price_paise", 0)) for i in items)
        programs.append(
            {
                "function_id": sec.get("function_id"),
                "name": sec.get("title") or "Program",
                "event_date": sec.get("event_date"),
                "time_label": sec.get("time_label"),
                "venue": sec.get("venue"),
                "services": [
                    {"count": int(i.get("quantity", 1)), "name": str(i.get("description", ""))[:120]}
                    for i in items
                    if i.get("description")
                ],
            }
        )
    return {
        "title": raw.get("title") or "Quotation",
        "intro": raw.get("intro"),
        "programs": programs,
        "package_price_paise": price,
        "discount_paise": min(int(raw.get("discount_paise", 0)), price),
        "gst_rate": raw.get("gst_rate", 18),
        "tax_mode": raw.get("tax_mode", "exclusive"),
        "terms": raw.get("terms"),
        "valid_until": raw.get("valid_until"),
    }


def _content_of(v: QuotationVersion) -> schemas.QuoteContent | None:
    if v.content is None:
        return None
    raw = v.content if v.content.get("version") == 2 else _legacy_content(v.content)
    return schemas.QuoteContent.model_validate(raw)


def _file_url(q: Quotation, v: QuotationVersion) -> str:
    if v.kind == QuoteKind.BUILT:
        base = get_settings().api_public_url.rstrip("/")
        return f"{base}/api/v1/billing/quotations/{q.id}/versions/{v.version}/file"
    assert v.file_key is not None
    return get_storage().presign_download(v.file_key, 900)


async def _quotation_out(db: AsyncSession, q: Quotation) -> schemas.QuotationOut:
    client_name = await db.scalar(select(Client.full_name).where(Client.id == q.client_id)) or ""
    invoice_ids = list(
        await db.scalars(
            select(Invoice.id)
            .where(Invoice.quotation_id == q.id, Invoice.status == InvoiceStatus.ISSUED)
            .order_by(Invoice.created_at.desc(), Invoice.id)
        )
    )
    latest = _latest(q)
    editable = latest.kind == QuoteKind.BUILT and latest.sent_at is None
    booking = await _booking(db, q.studio_id, q.order_id)
    content = _content_of(latest)
    if content is not None and editable and booking is not None:
        content = _with_booking(content, booking)  # drafts follow the booking
    out_of_date: list[str] = []
    if (
        booking is not None
        and not editable
        and latest.booking_stamp
        and latest.booking_stamp != booking.stamp
    ):
        frozen = _content_of(latest)
        out_of_date = (_changes(frozen, booking) if frozen else []) or [
            "The booking changed after this quotation"
        ]
    studio = await db.get_one(Studio, q.studio_id)
    versions = [
        schemas.QuotationVersionOut(
            version=v.version,
            kind=v.kind,
            file_size=v.file_size,
            note=v.note,
            created_at=v.created_at,
            sent_at=v.sent_at,
            total_paise=v.total_paise,
            download_url=_file_url(q, v),
        )
        for v in sorted(q.versions, key=lambda v: v.version, reverse=True)
    ]
    return schemas.QuotationOut(
        id=q.id,
        number=q.number,
        title=q.title,
        client_id=q.client_id,
        client_name=client_name,
        order_id=q.order_id,
        amount_paise=q.amount_paise,
        current_version=latest.version,
        accepted_version=q.accepted_version,
        client_accepted_version=q.client_accepted_version,
        client_accepted_at=q.client_accepted_at,
        web_quote_at=q.web_quote_at,
        client_accepted_name=q.client_accepted_name,
        client_comments=await _comments(db, q.id, newest_first=True),
        versions=versions,
        invoice_ids=invoice_ids,
        editable=editable,
        content=content,
        totals=quote_totals(content) if content else None,
        out_of_date=out_of_date,
        valid_until=q.valid_until if _latest_sent(q) else (content.valid_until if content else None),
        expired=is_expired(q, _studio_today(studio)),
        price_display=price_display(content, studio) if content else billing.price_display_of(studio),
        created_at=q.created_at,
        updated_at=q.updated_at,
    )


def price_display(content: schemas.QuoteContent, studio: Studio) -> schemas.PriceDisplay:
    """Itemised or total-only: the quotation's own choice, else the studio's billing setting."""
    return content.price_display or billing.price_display_of(studio)


def is_expired(q: Quotation, today: date) -> bool:
    """The sent quotation's validity has passed and nobody has accepted it yet."""
    sent = _latest_sent(q)
    return (
        sent is not None
        and q.valid_until is not None
        and q.valid_until < today
        and q.accepted_version is None
        and q.client_accepted_version != sent.version
    )


async def _load_quotation(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, *, lock: bool = False
) -> Quotation:
    """The studio's quotation with its versions. `lock` holds the row until commit, so a draft save
    and a send of the same quotation never interleave (a sent version must never change)."""
    query = (
        select(Quotation)
        .where(Quotation.id == quotation_id, Quotation.studio_id == ctx.studio_id)
        .options(selectinload(Quotation.versions))
        .execution_options(populate_existing=True)
    )
    q = await db.scalar(query.with_for_update(of=Quotation) if lock else query)
    if q is None:
        raise NotFoundError("Quotation not found.")
    return q


async def _order_quotation(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Quotation | None:
    return await db.scalar(
        select(Quotation)
        .where(Quotation.studio_id == ctx.studio_id, Quotation.order_id == order_id)
        .options(selectinload(Quotation.versions))
        .order_by(Quotation.created_at)
        .limit(1)
    )


def _audit(db: AsyncSession, ctx: StudioContext, action: str, q: Quotation, **data: Any) -> None:
    audit.record(
        db,
        action,
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="quotation",
        entity_id=q.id,
        data=data or None,
    )


async def create_quotation(
    db: AsyncSession, ctx: StudioContext, data: schemas.QuotationIn
) -> schemas.QuotationOut:
    """An uploaded quotation. On a booking that already has one, the upload becomes its next version."""
    billing.require_manage(ctx)
    client = await db.scalar(
        select(Client).where(Client.id == data.client_id, Client.studio_id == ctx.studio_id)
    )
    if client is None:
        raise UnprocessableError("Client not found.", code="invalid_client")
    if data.order_id and not await db.scalar(
        select(Order.id).where(
            Order.id == data.order_id,
            Order.studio_id == ctx.studio_id,
            Order.client_id == client.id,
        )
    ):
        raise UnprocessableError("Booking not found for this client.", code="invalid_order")
    if data.order_id and (existing := await _order_quotation(db, ctx, data.order_id)):
        return await add_quotation_version(
            db,
            ctx,
            existing.id,
            schemas.QuotationVersionIn(key=data.key, note=data.note, amount_paise=data.amount_paise),
        )
    kind, size = await _verify_upload(ctx, data.key)
    booking = await _booking(db, ctx.studio_id, data.order_id)
    profile = await billing.default_profile(db, ctx)
    q = Quotation(
        studio_id=ctx.studio_id,
        client_id=client.id,
        order_id=data.order_id,
        number=await billing.next_quote_number(db, profile.id),
        title=data.title,
        amount_paise=data.amount_paise,
    )
    q.versions = [
        QuotationVersion(
            version=1,
            kind=kind,
            file_key=data.key,
            file_size=size,
            note=data.note,
            uploaded_by=ctx.user.id,
            booking_stamp=booking.stamp if booking else None,
        )
    ]
    db.add(q)
    await db.flush()
    _audit(db, ctx, "quotation.created", q, source="upload")
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def add_quotation_version(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, data: schemas.QuotationVersionIn
) -> schemas.QuotationOut:
    """A revised upload becomes the shared version; older versions stay in the history."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id)
    kind, size = await _verify_upload(ctx, data.key)
    booking = await _booking(db, ctx.studio_id, q.order_id)
    q.versions.append(
        QuotationVersion(
            version=_latest(q).version + 1,
            kind=kind,
            file_key=data.key,
            file_size=size,
            note=data.note,
            uploaded_by=ctx.user.id,
            booking_stamp=booking.stamp if booking else None,
        )
    )
    if data.amount_paise is not None:
        q.amount_paise = data.amount_paise
    q.updated_at = _now()
    _audit(db, ctx, "quotation.revised", q, source="upload")
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def build_quotation(
    db: AsyncSession, ctx: StudioContext, data: schemas.QuotationBuildIn, *, commit: bool = True
) -> schemas.QuotationOut:
    """Starts a quotation in the maker from the booking. If the booking already has a quotation
    (made or uploaded), this adds a made-in-app draft as its next version."""
    billing.require_manage(ctx)
    booking = await _booking(db, ctx.studio_id, data.order_id)
    if booking is None:
        raise NotFoundError("Booking not found.")
    existing = await _order_quotation(db, ctx, data.order_id)
    if existing is not None and _latest(existing).kind == QuoteKind.BUILT:
        if _latest(existing).sent_at is None:
            return await _quotation_out(db, existing)  # a draft is already open
        if not commit:
            raise ConflictError("A sent quotation already exists for this booking.")
        return await revise_quotation(db, ctx, existing.id, schemas.QuotationReviseIn())
    content = await _starting_content(db, ctx, booking)
    if data.copy_from is not None:
        content = await _copied_content(db, ctx, data.copy_from, content)
    totals = quote_totals(content)
    version = QuotationVersion(
        kind=QuoteKind.BUILT,
        content=content.model_dump(mode="json"),
        total_paise=totals.total_paise,
        uploaded_by=ctx.user.id,
        booking_stamp=booking.stamp,
    )
    if existing is None:
        profile = await billing.default_profile(db, ctx)
        q = Quotation(
            studio_id=ctx.studio_id,
            client_id=booking.order.client_id,
            order_id=booking.order.id,
            number=await billing.next_quote_number(db, profile.id),
            title=content.title,
            amount_paise=totals.total_paise or None,
        )
        version.version = 1
        q.versions = [version]
        db.add(q)
        await db.flush()
        _audit(db, ctx, "quotation.created", q, source="maker")
    else:
        q = existing
        version.version = _latest(q).version + 1
        q.versions.append(version)
        q.updated_at = _now()
        _audit(db, ctx, "quotation.revised", q, source="maker")
    if commit:
        await db.commit()
    else:
        await db.flush()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def _copied_content(
    db: AsyncSession, ctx: StudioContext, source_id: uuid.UUID, start: schemas.QuoteContent
) -> schemas.QuoteContent:
    """The booking's starting quotation with another quotation's items, price, add-ons, notes, terms
    and layout. Programs keep this booking's dates and venues; what's included is copied by name."""
    source = await _load_quotation(db, ctx, source_id)
    built = [v for v in source.versions if v.kind == QuoteKind.BUILT and v.content]
    if not built:
        raise UnprocessableError(
            "That quotation was uploaded as a file, so there's nothing to copy.", code="quotation_not_built"
        )
    old = schemas.QuoteContent.model_validate(built[-1].content)
    services = {p.name.casefold(): p.services for p in old.programs}
    prices = {p.name.casefold(): (p.price_paise, p.included) for p in old.programs}
    merged = start.model_dump()
    merged.update(
        old.model_dump(
            include={
                "intro",
                "deliverables",
                "complimentary",
                "discount_mode",
                "discount_paise",
                "discount_percent",
                "gst_rate",
                "tax_mode",
                "add_ons",
                "notes",
                "terms_snippet_ids",
                "layout",
                "pricing",
                "price_display",
            }
        )
    )
    # The booking's agreed total wins; the other quotation's price only fills an empty one.
    merged["package_price_paise"] = start.package_price_paise or old.package_price_paise
    if merged["discount_mode"] == "amount" and merged["discount_paise"] > merged["package_price_paise"]:
        merged["discount_paise"] = 0  # a bigger discount than this booking's price can't carry over
    merged["programs"] = []
    for p in start.programs:
        key = p.name.casefold()
        price, included = prices.get(key, (p.price_paise, p.included))
        merged["programs"].append(
            {
                **p.model_dump(),
                "services": [x.model_dump() for x in services.get(key, p.services)],
                "price_paise": price,
                "included": included,
            }
        )
    return schemas.QuoteContent.model_validate(merged)


async def save_draft(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, data: schemas.QuotationDraftIn
) -> schemas.QuotationOut:
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id, lock=True)
    latest = _latest(q)
    if latest.kind != QuoteKind.BUILT or latest.sent_at is not None:
        raise ConflictError(
            "This version was already sent. Start a revision to change it.", code="quotation_sent"
        )
    booking = await _booking(db, ctx.studio_id, q.order_id)
    if data.content.tax_mode != TaxMode.NONE:
        billing.check_tax_rates(ctx, [data.content.gst_rate])
    await terms_library.check_picked(db, ctx.studio_id, data.content.terms_snippet_ids)
    prefix = quote_image_prefix(ctx.studio_id)
    keys = [b.image_key for b in data.content.layout.blocks]
    if data.content.layout.design is not None:
        keys.append(data.content.layout.design.cover_image_key)
    if any(k and not k.startswith(prefix) for k in keys):
        raise UnprocessableError("Image not found. Please upload it again.", code="invalid_upload")
    design = data.content.layout.design
    if design is not None and design.model_dump(mode="json") != (
        (latest.content or {}).get("layout", {}).get("design")
    ):
        await billing.require_builder(db, ctx)
    content = _with_booking(data.content, booking) if booking else data.content
    totals = quote_totals(content)
    latest.content = content.model_dump(mode="json")
    latest.total_paise = totals.total_paise
    latest.booking_stamp = booking.stamp if booking else None
    q.title = content.title
    q.amount_paise = totals.total_paise or None
    q.updated_at = _now()
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def revise_quotation(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, data: schemas.QuotationReviseIn
) -> schemas.QuotationOut:
    """A new made-in-app draft: after the latest version was sent, or (with `keep_draft`) to keep
    the current draft as a version of its own. Items and prices are carried over (from the last
    made-in-app version, or the booking if there is none)."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id, lock=True)
    latest = _latest(q)
    note = data.note
    if latest.kind == QuoteKind.BUILT and latest.sent_at is None:
        if not data.keep_draft:
            return await _quotation_out(db, q)  # the draft is already open
        # The draft stays as it is (read-only from now on) under its name; the copy is edited.
        latest.note = data.note or latest.note or "Saved draft"
        note = None
    booking = await _booking(db, ctx.studio_id, q.order_id)
    last_built = max(
        (v for v in q.versions if v.kind == QuoteKind.BUILT), key=lambda v: v.version, default=None
    )
    content = _content_of(last_built) if last_built else None
    if content is None:
        if booking is None:
            raise UnprocessableError(
                "Link this quotation to a booking to make it in the app.", code="no_booking"
            )
        content = await _starting_content(db, ctx, booking)
    elif booking is not None and data.refresh_from_booking:
        content = _with_booking(content, booking)
    today = _now().date()
    if content.valid_until is not None and content.valid_until < today:
        # A revision of an expired quote is valid again for the letterhead's usual period.
        profile = await _quote_profile(db, q.studio_id, content)
        days = profile.quote_valid_days if profile else 30
        content = content.model_copy(update={"valid_until": today + timedelta(days=days)})
    totals = quote_totals(content)
    q.versions.append(
        QuotationVersion(
            version=latest.version + 1,
            kind=QuoteKind.BUILT,
            content=content.model_dump(mode="json"),
            total_paise=totals.total_paise,
            note=note,
            uploaded_by=ctx.user.id,
            booking_stamp=booking.stamp if booking else None,
        )
    )
    q.updated_at = _now()
    _audit(db, ctx, "quotation.revised", q, source="maker")
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


def lines_of(text: str | None) -> list[str]:
    """One point per non-empty line, without any bullet the studio typed."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip().lstrip("\u2022*-\u2013\u00b7").strip()
        if line:
            out.append(line)
    return out


async def _quote_profile(
    db: AsyncSession, studio_id: uuid.UUID, content: schemas.QuoteContent | None = None
) -> BusinessProfile | None:
    """The letterhead chosen in the maker, or the studio's default one."""
    chosen = content.business_profile_id if content else None
    query = select(BusinessProfile).where(BusinessProfile.studio_id == studio_id)
    if chosen is not None:
        found = await db.scalar(query.where(BusinessProfile.id == chosen))
        if found is not None:
            return found
    return await db.scalar(
        query.order_by(BusinessProfile.is_default.desc(), BusinessProfile.created_at).limit(1)
    )


async def _with_policy(
    db: AsyncSession, studio_id: uuid.UUID, content: schemas.QuoteContent, profile: BusinessProfile | None
) -> schemas.QuoteContent:
    """A draft prints the studio's current payment policy (from the business profile) and its
    terms: the snippets picked from the terms library, in their order, or else the profile's
    terms. Drafts made before these moved to the profile keep their own until the profile has some."""
    update: dict[str, Any] = {}
    if profile is not None and profile.quote_payment_terms:
        update["payment_terms"] = [x[:300] for x in lines_of(profile.quote_payment_terms)][:20]
    if content.terms_snippet_ids is not None:
        update["terms"] = await terms_library.picked_text(db, studio_id, content.terms_snippet_ids)
    elif profile is not None and profile.quote_terms:
        update["terms"] = profile.quote_terms
    return content.model_copy(update=update) if update else content


async def _freeze_sent(db: AsyncSession, q: Quotation) -> None:
    """Marks the latest version as sent; a made-in-app version keeps the booking details, payment
    policy and terms it was sent with, and must be complete."""
    latest = _latest(q)
    if latest.sent_at is not None:
        return
    booking = await _booking(db, q.studio_id, q.order_id)
    studio = await db.get_one(Studio, q.studio_id)
    q.valid_until = None
    q.expiry_reminded_on = None
    if latest.kind == QuoteKind.BUILT:
        content = _content_of(latest)
        if content is not None:
            if booking is not None:
                content = _with_booking(content, booking)
            problems = quote_problems(content)
            if problems:
                raise UnprocessableError(
                    "Finish the quotation before sending it: " + ", ".join(problems) + ".",
                    code="quotation_incomplete",
                )
            content = await _with_policy(
                db, q.studio_id, content, await _quote_profile(db, q.studio_id, content)
            )
            content = _with_frozen_colours(content)
            # The sent version keeps the price display it was sent with, whatever the setting later.
            content = content.model_copy(update={"price_display": price_display(content, studio)})
            q.valid_until = content.valid_until
            latest.content = content.model_dump(mode="json")
            latest.total_paise = quote_totals(content).total_paise
    if booking is not None:
        latest.booking_stamp = booking.stamp
    latest.sent_at = _now()
    if latest.kind == QuoteKind.BUILT:
        from app.features.billing import web_quote

        await web_quote.claim(db, q)


async def mark_sent(db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID) -> schemas.QuotationOut:
    """For quotes sent outside the app (printed, emailed): freezes the latest version."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id, lock=True)
    await _freeze_sent(db, q)
    _audit(db, ctx, "quotation.sent", q, version=_latest(q).version)
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def accept_for_order(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> int | None:
    """Confirm the family's accepted version, falling back to the latest sent quote."""
    q = await _order_quotation(db, ctx, order_id)
    if q is None:
        return None
    sent = [v for v in q.versions if v.sent_at is not None]
    if q.accepted_version and any(v.version == q.accepted_version for v in sent):
        return q.accepted_version  # the studio already confirmed the agreed version
    client_agreement = next((v for v in sent if v.version == q.client_accepted_version), None)
    agreed = client_agreement or max(sent or q.versions, key=lambda v: v.version)
    if agreed.sent_at is None:
        await _freeze_sent(db, q)
    q.accepted_version = agreed.version
    _audit(db, ctx, "quotation.accepted", q, version=agreed.version)
    return agreed.version


async def invoice_lines(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID
) -> schemas.QuoteInvoiceLines:
    """Invoice lines from the agreed (else latest) made-in-app version: the package (after the
    discount) and each add-on the family chose."""
    billing.require_manage(ctx)
    content = agreed_content(await _load_quotation(db, ctx, quotation_id))
    if content is None:
        raise UnprocessableError(
            "This quotation was uploaded, so it has no items to copy.", code="quotation_not_itemised"
        )
    lines = content_lines(content, total_only=price_display(content, ctx.studio) == "total_only")
    if not lines:
        raise UnprocessableError("The quotation has no price to invoice.", code="quotation_not_itemised")
    return schemas.QuoteInvoiceLines(
        tax_mode=content.tax_mode, lines=lines, business_profile_id=content.business_profile_id
    )


def agreed_content(q: Quotation) -> schemas.QuoteContent | None:
    """Use the exact accepted version, including a family acceptance before booking."""
    accepted = q.accepted_version or q.client_accepted_version
    if accepted is not None:
        chosen = next((v for v in q.versions if v.version == accepted), None)
    else:
        chosen = max(
            (v for v in q.versions if v.kind == QuoteKind.BUILT), key=lambda v: v.version, default=None
        )
    return _content_of(chosen) if chosen is not None and chosen.kind == QuoteKind.BUILT else None


async def order_quote_content(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID
) -> tuple[uuid.UUID | None, schemas.QuoteContent | None]:
    """The booking's quotation id and its agreed made-in-app content (either may be None)."""
    q = await _order_quotation(db, ctx, order_id)
    if q is None:
        return None, None
    return q.id, agreed_content(q)


def content_lines(content: schemas.QuoteContent, *, total_only: bool = False) -> list[schemas.LineIn]:
    """Invoice lines for a quotation: the package (after the discount) and each chosen add-on.
    A total-only quotation becomes one line for the whole amount, as the family saw it."""
    rate = content.gst_rate if content.tax_mode != TaxMode.NONE else 0
    names = ", ".join(p.name for p in content.programs)
    package = f"{content.title}" + (f" ({names})" if names else "")
    lines: list[schemas.LineIn] = []
    if total_only:
        net = content.package_price_paise - content.discount_paise
        net += sum(a.amount_paise for a in content.add_ons if a.included)
        if net > 0:
            lines.append(schemas.LineIn(description=package[:300], unit_price_paise=net, gst_rate=rate))
        return lines
    if content.pricing == "per_function" and not content.discount_paise:
        # One line per priced function, so the invoice matches the quotation.
        for p in content.programs:
            if not p.included and p.price_paise:
                when = f" ({p.event_date:%d %b %Y})" if p.event_date else ""
                lines.append(
                    schemas.LineIn(
                        description=f"{p.name}{when}"[:300], unit_price_paise=p.price_paise, gst_rate=rate
                    )
                )
    elif content.package_price_paise - content.discount_paise > 0:
        lines.append(
            schemas.LineIn(
                description=package[:300],
                unit_price_paise=content.package_price_paise - content.discount_paise,
                gst_rate=rate,
            )
        )
    for add in content.add_ons:
        if add.included and add.price_paise > 0:
            label = f"{add.name} ({add.unit})" if add.unit else add.name
            lines.append(
                schemas.LineIn(
                    description=label[:300],
                    quantity=add.quantity,
                    unit_price_paise=add.price_paise,
                    gst_rate=rate,
                )
            )
    return lines


async def get_quotation(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID
) -> schemas.QuotationOut:
    billing.require_read(ctx)
    return await _quotation_out(db, await _load_quotation(db, ctx, quotation_id))


async def list_quotations(
    db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID | None, order_id: uuid.UUID | None
) -> list[schemas.QuotationOut]:
    billing.require_read(ctx)
    query = (
        select(Quotation)
        .where(Quotation.studio_id == ctx.studio_id)
        .options(selectinload(Quotation.versions))
    )
    if client_id:
        query = query.where(Quotation.client_id == client_id)
    if order_id:
        query = query.where(Quotation.order_id == order_id)
    rows = await db.scalars(query.order_by(Quotation.updated_at.desc()).limit(200))
    return [await _quotation_out(db, q) for q in rows]


# --- rendered documents ------------------------------------------------------------------


async def _letterhead(db: AsyncSession, p: BusinessProfile) -> pdf.Letterhead:
    from app.features.studios.models import Studio

    studio = await db.get_one(Studio, p.studio_id)
    return pdf.Letterhead(
        name=p.name,
        address=p.address,
        phone=p.phone,
        email=p.email,
        gstin=p.gstin,
        state_code=p.state_code,
        bank_details=p.bank_details,
        links=[(x.label, x.url) for x in social_links(studio)],
        country=studio.country,
        upi_id=p.upi_id,
        signature=await _signature(p),
    )


async def _signature(p: BusinessProfile) -> bytes | None:
    """The letterhead's signature image; a missing or unreadable file just leaves it off."""
    if not p.signature_key:
        return None
    try:
        return await get_storage().get(p.signature_key)
    except Exception:  # a document must still render without its signature
        log.warning("billing.signature_unreadable", profile_id=str(p.id))
        return None


def _frozen_layout(look: dict[str, Any] | None) -> tuple[schemas.InvoiceLayout, str | None] | None:
    """An invoice's own look (Invoice.look), or None when it has none or it no longer reads."""
    if not look:
        return None
    try:
        return schemas.InvoiceLayout.model_validate(look.get("layout") or {}), look.get("brand")
    except ValueError:
        return None


def _invoice_look(
    studio: Studio,
    layout: schemas.InvoiceLayout | None = None,
    frozen: dict[str, Any] | None = None,
) -> pdf.InvoiceLayoutData:
    """The look to print with: a design being tried out, else the invoice's own, else the studio's."""
    brand = studio.brand_color
    kept = None if layout else _frozen_layout(frozen)
    if kept:
        layout, brand = kept
    lay = layout or billing.invoice_layout_of(studio)
    accent = (
        (brand or schemas.QUOTE_ACCENTS["espresso"])
        if lay.accent == "brand"
        else schemas.QUOTE_ACCENTS[lay.accent]
    )
    return pdf.InvoiceLayoutData(
        accent=accent,
        page_size=lay.page_size,
        margins=lay.margins,
        title_text=lay.title_text,
        labels=lay.labels.model_dump(),
        show_sac=lay.show_sac,
        show_quantity=lay.show_quantity,
        show_tax_columns=lay.show_tax_columns,
        show_received=lay.show_received,
        order=list(lay.order),
        hidden=list(lay.hidden),
        footer_text=lay.footer_text,
        design=lay.design,
    )


async def invoice_design_preview(
    db: AsyncSession, ctx: StudioContext, data: schemas.InvoiceDesign
) -> Document:
    """The studio's latest invoice drawn with a design that isn't saved yet; a sample when there's none."""
    billing.require_read(ctx)
    latest = await db.scalar(
        select(Invoice.id)
        .where(Invoice.studio_id == ctx.studio_id)
        .order_by(Invoice.issue_date.desc(), Invoice.created_at.desc())
        .limit(1)
    )
    if latest is not None:
        return await _invoice_document(db, ctx.studio_id, latest, data.layout)
    profile = await billing.default_profile(db, ctx)
    line = gst.line_amounts(1, 15_000_000, 18, TaxMode.EXCLUSIVE)
    split = gst.totals([line], intra_state=True)
    today = _studio_today(ctx.studio)
    content = await asyncio.to_thread(
        pdf.invoice_pdf,
        pdf.InvoiceData(
            letterhead=await _invoice_letterhead(db, profile, ctx.studio),
            number="SAMPLE-001",
            issue_date=today,
            due_date=None,
            client_name="Sample client",
            client_address=None,
            client_phone=None,
            place_of_supply=profile.state_code or "07",
            tax_mode="exclusive",
            lines=[
                pdf.InvoiceLineData(
                    description="Wedding photography (sample)",
                    sac_code="998383",
                    quantity=1,
                    unit_price_paise=15_000_000,
                    gst_rate=18,
                    taxable_paise=line.taxable_paise,
                    tax_paise=line.tax_paise,
                )
            ],
            subtotal_paise=split.subtotal_paise,
            cgst_paise=split.cgst_paise,
            sgst_paise=split.sgst_paise,
            igst_paise=split.igst_paise,
            total_paise=split.total_paise,
            paid_paise=5_000_000,
            notes="A sample, so you can see your design.",
            cancelled=False,
            version=1,
            layout=_invoice_look(ctx.studio, data.layout),
            payments=[pdf.InvoicePaymentData(today, "upi", 5_000_000, "SAMPLE-RCPT")],
            today=today,
        ),
    )
    return Document(filename="invoice-sample.pdf", content=content)


def _studio_today(studio: Studio) -> date:
    """Today where the studio works, for "Overdue" on its invoices."""
    try:
        return datetime.now(ZoneInfo(studio.timezone)).date()
    except Exception:  # an unknown zone falls back to UTC rather than breaking the document
        return _now().date()


async def _invoice_letterhead(db: AsyncSession, profile: BusinessProfile, studio: Studio) -> pdf.Letterhead:
    """The letterhead with the studio's logo, printed at the top of every invoice."""
    letterhead = await _letterhead(db, profile)
    letterhead.logo = await _stored_image(studio.logo_key)
    return letterhead


async def _booking_dates(
    db: AsyncSession, studio_id: uuid.UUID, order_id: uuid.UUID | None
) -> tuple[str | None, list[date]]:
    """The booking's title and its functions' dates (those decided), for the invoice's summary band."""
    if order_id is None:
        return None, []
    title = await db.scalar(select(Order.title).where(Order.id == order_id, Order.studio_id == studio_id))
    if title is None:
        return None, []
    days = await db.scalars(
        select(EventFunction.event_date).where(
            EventFunction.order_id == order_id, EventFunction.event_date.is_not(None)
        )
    )
    return title, [d for d in days if d is not None]


def _payment_lines(payments: list[Payment]) -> list[pdf.InvoicePaymentData]:
    return [
        pdf.InvoicePaymentData(
            paid_on=p.paid_on,
            method=str(p.method),
            amount_paise=p.amount_paise,
            receipt_number=p.receipt_number,
            reference=p.reference,
        )
        for p in sorted(payments, key=lambda p: (p.paid_on, p.receipt_number))
    ]


async def _invoice_view_url(db: AsyncSession, studio_id: uuid.UUID, invoice_id: uuid.UUID) -> str | None:
    """The invoice's live share link, if the studio has shared it (rendering never creates one)."""
    token = await db.scalar(
        select(ShareLink.token).where(
            ShareLink.studio_id == studio_id,
            ShareLink.document_type == ShareDocument.INVOICE,
            ShareLink.document_id == invoice_id,
            ShareLink.revoked_at.is_(None),
            ShareLink.expires_at > _now(),
        )
    )
    return _share_url(token, ShareDocument.INVOICE) if token else None


async def _render_invoice(
    db: AsyncSession,
    studio: Studio,
    inv: Invoice,
    profile: BusinessProfile,
    client: Client,
    payments: list[Payment],
    *,
    layout: schemas.InvoiceLayout | None = None,
    view_url: str | None = None,
    draft: bool = False,
) -> bytes:
    title, days = await _booking_dates(db, studio.id, inv.order_id)
    gst_region = region_of(studio.country).gst
    return await asyncio.to_thread(
        pdf.invoice_pdf,
        pdf.InvoiceData(
            letterhead=await _invoice_letterhead(db, profile, studio),
            number=inv.number,
            issue_date=inv.issue_date,
            due_date=inv.due_date,
            client_name=client.full_name,
            client_address=client.address,
            client_phone=client.phone,
            client_company=client.company,
            place_of_supply=inv.place_of_supply,
            tax_mode=inv.tax_mode,
            lines=[
                pdf.InvoiceLineData(
                    description=li.description,
                    sac_code=li.sac_code,
                    quantity=li.quantity,
                    unit_price_paise=li.unit_price_paise,
                    gst_rate=li.gst_rate,
                    taxable_paise=li.taxable_paise,
                    tax_paise=li.tax_paise,
                )
                for li in inv.lines
            ],
            subtotal_paise=inv.subtotal_paise,
            cgst_paise=inv.cgst_paise,
            sgst_paise=inv.sgst_paise,
            igst_paise=inv.igst_paise,
            total_paise=inv.total_paise,
            paid_paise=sum(p.amount_paise for p in payments),
            notes=inv.notes,
            cancelled=inv.status == InvoiceStatus.CANCELLED,
            version=inv.version,
            layout=_invoice_look(studio, layout, inv.look),
            client_gstin=client.gstin if gst_region else None,
            booking_title=title,
            event_dates=days,
            payments=_payment_lines(payments),
            view_url=view_url,
            today=_studio_today(studio),
            draft=draft,
        ),
    )


async def _invoice_document(
    db: AsyncSession,
    studio_id: uuid.UUID,
    invoice_id: uuid.UUID,
    layout: schemas.InvoiceLayout | None = None,
) -> Document:
    inv = await db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.studio_id == studio_id)
        .options(selectinload(Invoice.lines))
    )
    if inv is None:
        raise NotFoundError("Invoice not found.")
    profile = await db.get_one(BusinessProfile, inv.business_profile_id)
    client = await db.get_one(Client, inv.client_id)
    payments = list(
        await db.scalars(select(Payment).where(Payment.invoice_id == inv.id, Payment.voided_at.is_(None)))
    )
    content = await _render_invoice(
        db,
        await db.get_one(Studio, studio_id),
        inv,
        profile,
        client,
        payments,
        layout=layout,
        view_url=await _invoice_view_url(db, studio_id, inv.id),
    )
    return Document(filename=f"invoice-{inv.number}.pdf", content=content)


async def invoice_draft_preview(
    db: AsyncSession, ctx: StudioContext, data: schemas.InvoiceIn, invoice_id: uuid.UUID | None
) -> Document:
    """The invoice editor's unsaved values as the PDF they would print (the live preview). The
    amounts are worked out exactly as saving would; nothing is saved and no number is used up.
    A revision shows the payments already on the invoice; a new one shows those ticked to count
    towards it."""
    draft, profile, client, existing = await billing.draft_invoice(db, ctx, data, invoice_id)
    if existing is not None:
        payments = list(
            await db.scalars(
                select(Payment).where(Payment.invoice_id == existing.id, Payment.voided_at.is_(None))
            )
        )
    elif data.apply_payment_ids:
        payments = list(
            await db.scalars(
                select(Payment).where(
                    Payment.id.in_(data.apply_payment_ids),
                    Payment.studio_id == ctx.studio_id,
                    Payment.client_id == client.id,
                    Payment.invoice_id.is_(None),
                    Payment.voided_at.is_(None),
                )
            )
        )
    else:
        payments = []
    content = await _render_invoice(
        db,
        ctx.studio,
        draft,
        profile,
        client,
        payments,
        view_url=await _invoice_view_url(db, ctx.studio_id, existing.id) if existing else None,
        draft=True,
    )
    return Document(filename=f"invoice-{draft.number}-preview.pdf", content=content)


async def _receipt_document(db: AsyncSession, studio_id: uuid.UUID, payment_id: uuid.UUID) -> Document:
    pay = await db.scalar(select(Payment).where(Payment.id == payment_id, Payment.studio_id == studio_id))
    if pay is None or pay.credit_note_id is not None:  # a refund is printed on its credit note
        raise NotFoundError("Receipt not found.")
    profile = await db.get_one(BusinessProfile, pay.business_profile_id)
    client = await db.get_one(Client, pay.client_id)
    invoice_number = (
        await db.scalar(select(Invoice.number).where(Invoice.id == pay.invoice_id))
        if pay.invoice_id
        else None
    )
    title = await db.scalar(select(Order.title).where(Order.id == pay.order_id)) if pay.order_id else None
    studio = await db.get_one(Studio, studio_id)
    # A receipt follows its invoice's look; one not yet against an invoice, the studio's.
    kept = (
        await db.scalar(select(Invoice.look).where(Invoice.id == pay.invoice_id)) if pay.invoice_id else None
    )
    lay = _invoice_look(studio, frozen=kept)
    data = pdf.ReceiptData(
        letterhead=await _letterhead(db, profile),
        number=pay.receipt_number,
        paid_on=pay.paid_on,
        client_name=client.full_name,
        amount_paise=pay.amount_paise,
        method=pay.method,
        reference=pay.reference,
        invoice_number=invoice_number,
        booking_title=title,
        notes=pay.notes,
        voided=pay.voided_at is not None,
        payer_name=pay.payer_name,
    )
    if lay.design is not None:
        from app.features.billing.render import sheets

        data.letterhead.logo = await _stored_image(studio.logo_key)
        content = await asyncio.to_thread(
            sheets.receipt_pdf, data, lay.design, lay.accent, lay.page_size, lay.margins
        )
    else:
        content = await asyncio.to_thread(pdf.receipt_pdf, data)
    return Document(filename=f"receipt-{pay.receipt_number}.pdf", content=content)


async def _order_document(db: AsyncSession, ctx_or_studio: StudioContext, order_id: uuid.UUID) -> Document:
    ctx = ctx_or_studio
    order = await db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.studio_id == ctx.studio_id)
        .options(
            selectinload(Order.functions)
            .selectinload(EventFunction.crew_links)
            .selectinload(FunctionCrew.crew_member),
            selectinload(Order.contacts),
            selectinload(Order.client),
        )
    )
    if order is None:
        raise NotFoundError("Booking not found.")
    profile = await billing.default_profile(db, ctx)
    paid = (await billing.paid_for_orders(db, [order.id])).get(order.id, 0)
    functions = [
        pdf.OrderFunctionData(
            name=f.name,
            when=(pdf.fmt_date(f.event_date) or "Date to be decided")
            + (" (tentative)" if f.date_tentative else "")
            + (f" {f.start_time.strftime('%I:%M %p').lstrip('0')}" if f.start_time else ""),
            venue=f.venue,
            crew=", ".join(link.crew_member.name for link in f.crew_links),
        )
        for f in order.functions
    ]
    lay = _invoice_look(ctx.studio)
    data = pdf.OrderData(
        letterhead=await _letterhead(db, profile),
        title=order.title,
        client_name=order.client.full_name,
        client_phone=order.client.phone,
        package_name=order.package_name,
        total_paise=order.total_amount_paise,
        paid_paise=paid,
        status=order.status,
        functions=functions,
        contacts=[f"{c.name}{f' ({c.relation})' if c.relation else ''}: {c.phone}" for c in order.contacts],
        notes=order.notes,
        created_on=order.created_at.date(),
    )
    if lay.design is not None:
        from app.features.billing.render import sheets

        data.letterhead.logo = await _stored_image(ctx.studio.logo_key)
        content = await asyncio.to_thread(
            sheets.booking_pdf, data, lay.design, lay.accent, lay.page_size, lay.margins
        )
    else:
        content = await asyncio.to_thread(pdf.order_pdf, data)
    await db.commit()
    return Document(filename=f"booking-{order.id.hex[:8]}.pdf", content=content)


async def _quotation_document(
    db: AsyncSession,
    studio_id: uuid.UUID,
    quotation_id: uuid.UUID,
    version: int | None = None,
    draft: schemas.QuoteContent | None = None,
) -> Document:
    """The latest version (or a given one): made-in-app versions are rendered, uploads redirected."""
    query = (
        select(QuotationVersion)
        .join(Quotation, Quotation.id == QuotationVersion.quotation_id)
        .where(Quotation.id == quotation_id, Quotation.studio_id == studio_id)
    )
    if version is not None:
        query = query.where(QuotationVersion.version == version)
    v = await db.scalar(query.order_by(QuotationVersion.version.desc()).limit(1))
    if v is None:
        raise NotFoundError("Quotation not found.")
    if v.kind != QuoteKind.BUILT:
        assert v.file_key is not None
        ext = v.file_key.rsplit(".", 1)[-1]
        return Document(
            filename=f"quotation.{ext}", redirect_url=get_storage().presign_download(v.file_key, 300)
        )
    data = await _quote_data(db, studio_id, v, draft)
    return Document(
        filename=f"quotation-v{v.version}.pdf", content=await asyncio.to_thread(pdf.quotation_pdf, data)
    )


async def _quote_data(
    db: AsyncSession,
    studio_id: uuid.UUID,
    v: QuotationVersion,
    draft: schemas.QuoteContent | None = None,
) -> pdf.QuoteData:
    """Everything a made-in-app quotation version prints (the PDF and the web quote read the same)."""
    q = await db.get_one(Quotation, v.quotation_id)
    content = draft if draft is not None else _content_of(v)
    assert content is not None
    booking = await _booking(db, studio_id, q.order_id)
    if v.sent_at is None and booking is not None:
        content = _with_booking(content, booking)
    totals = quote_totals(content)
    client = await db.get_one(Client, q.client_id)
    profile = await _quote_profile(db, studio_id, content)
    if v.sent_at is None:
        content = await _with_policy(db, studio_id, content, profile)
    from app.features.studios.models import Studio

    studio = await db.get_one(Studio, studio_id)
    total_only = price_display(content, studio) == "total_only"
    valid_until = content.valid_until
    if v.sent_at is not None and q.valid_until is not None:
        # The family's latest sent version shows the date the studio may have extended.
        newest_sent = await db.scalar(
            select(func.max(QuotationVersion.version)).where(
                QuotationVersion.quotation_id == q.id, QuotationVersion.sent_at.is_not(None)
            )
        )
        if newest_sent == v.version:
            valid_until = q.valid_until
    brand_color = studio.brand_color
    if profile is not None:
        letterhead = await _letterhead(db, profile)
    else:
        letterhead = pdf.Letterhead(
            name=studio.name,
            address=studio.address,
            phone=studio.phone,
            email=studio.email,
            gstin=None,
            state_code=None,
            bank_details=None,
            links=[(x.label, x.url) for x in social_links(studio)],
            country=studio.country,
        )
    letterhead.logo = await _stored_image(studio.logo_key) if content.layout.logo != "none" else None
    data = pdf.QuoteData(
        letterhead=letterhead,
        title=content.title,
        number=q.number,
        client_name=client.full_name,
        client_phone=client.phone,
        bride_name=content.bride_name,
        groom_name=content.groom_name,
        version=v.version,
        issued_on=(v.sent_at or v.created_at).date(),
        valid_until=valid_until,
        intro=content.intro,
        programs=[
            pdf.QuoteProgramData(
                name=p.name,
                when=_when(p),
                venue=p.venue,
                services=[f"{x.count} - {x.name}" for x in p.services],
                note=p.note,
                price=(
                    ("Included" if p.included else pdf.rupees(p.price_paise or 0))
                    if content.pricing == "per_function" and not total_only
                    else None
                ),
            )
            for p in content.programs
        ],
        deliverables=[f"{d.count} - {d.name}" for d in content.deliverables],
        complimentary=[f"{d.count} - {d.name}" for d in content.complimentary],
        package_paise=totals.package_paise,
        discount_paise=totals.discount_paise,
        discount_percent=content.discount_percent,
        pricing=content.pricing,
        chosen_add_ons=[(a.name, a.unit, a.price_paise, a.quantity) for a in content.add_ons if a.included],
        optional_add_ons=[
            (a.name, a.unit, a.price_paise, a.quantity) for a in content.add_ons if not a.included
        ],
        gst_rate=content.gst_rate,
        tax_mode=content.tax_mode,
        gst_paise=totals.gst_paise,
        total_paise=totals.total_paise,
        notes=content.notes,
        payment_terms=content.payment_terms,
        terms=lines_of(content.terms),
        layout=await _layout_data(studio_id, content.layout, brand_color),
        event_dates=sorted(
            {d for p in content.programs for d in (p.event_date, p.end_date) if d is not None}
        ),
    )
    if total_only:
        # Only the total: no line prices, add-ons folded into it, no separate discount.
        data.layout.show_line_prices = False
        data.layout.show_discount = False
    return data


def _with_frozen_colours(content: schemas.QuoteContent) -> schemas.QuoteContent:
    """A sent version keeps its exact colours, even if the palette maker changes later."""
    from app.features.billing.render import design as designs

    d = content.layout.design
    if d is None or d.brand is None:
        return content
    frozen = d.model_copy(update={"colours": designs.resolve_colours(d, d.brand)})
    return content.model_copy(update={"layout": content.layout.model_copy(update={"design": frozen})})


def quote_image_prefix(studio_id: uuid.UUID) -> str:
    """Where a studio's quotation images live; only keys under it are printed."""
    return f"studios/{studio_id}/quote-images/"


def quote_image_upload(ctx: StudioContext, data: schemas.QuoteImageUploadIn) -> schemas.UploadTicket:
    billing.require_manage(ctx)
    ext = "png" if data.content_type == "image/png" else "jpg"
    key = f"{quote_image_prefix(ctx.studio_id)}{uuid.uuid4().hex}.{ext}"
    signed = get_storage().presign_upload(key, data.content_type, schemas.QUOTE_IMAGE_MAX_BYTES)
    return schemas.UploadTicket(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def _stored_image(key: str | None) -> bytes | None:
    """An image from storage for a PDF; a missing or unreadable file just leaves it off."""
    if not key:
        return None
    try:
        return await get_storage().get(key)
    except Exception:  # a document must still render without its images
        log.warning("billing.quote_image_unreadable", key=key)
        return None


async def _layout_data(
    studio_id: uuid.UUID, layout: schemas.QuoteLayout, brand_color: str | None
) -> pdf.QuoteLayoutData:
    """The design for the PDF: the accent resolved to a colour, image blocks with their bytes."""
    accent = (
        (brand_color or schemas.QUOTE_ACCENTS["espresso"])
        if layout.accent == "brand"
        else schemas.QUOTE_ACCENTS[layout.accent]
    )
    prefix = quote_image_prefix(studio_id)
    blocks = [
        pdf.QuoteBlockData(
            id=b.id,
            kind=b.kind,
            text=b.text,
            image=await _stored_image(b.image_key)
            if b.image_key and b.image_key.startswith(prefix)
            else None,
            align=b.align,
            size=b.size,
        )
        for b in layout.blocks
    ]
    values = layout.model_dump(exclude={"blocks", "accent", "design"})
    design = layout.design
    cover = None
    if design is not None:
        if design.brand is None:
            design = design.model_copy(update={"brand": accent})
        key = design.cover_image_key
        cover = await _stored_image(key) if key and key.startswith(prefix) else None
    return pdf.QuoteLayoutData(**values, blocks=blocks, accent=accent, design=design, cover_image=cover)


def _when(p: schemas.QuoteProgram) -> str:
    if p.event_date and p.end_date and p.end_date != p.event_date:
        day = f"{pdf.fmt_date(p.event_date)} to {pdf.fmt_date(p.end_date)}"
    else:
        day = pdf.fmt_date(p.event_date) if p.event_date else "Date to be decided"
    return ", ".join(x for x in (day, p.time_label) if x)


async def quotation_file(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, version: int
) -> Document:
    billing.require_read(ctx)
    return await _quotation_document(db, ctx.studio_id, quotation_id, version)


async def preview_draft(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, content: schemas.QuoteContent
) -> Document:
    """The PDF of the maker's current, unsaved content, for the live preview. Nothing is saved;
    the preview renders as the latest version would."""
    billing.require_manage(ctx)
    return await _quotation_document(db, ctx.studio_id, quotation_id, None, content)


async def render(
    db: AsyncSession, ctx: StudioContext, kind: ShareDocument, document_id: uuid.UUID
) -> Document:
    """Renders a document for a signed-in studio member (finance access is checked by callers)."""
    if kind == ShareDocument.INVOICE:
        return await _invoice_document(db, ctx.studio_id, document_id)
    if kind == ShareDocument.RECEIPT:
        return await _receipt_document(db, ctx.studio_id, document_id)
    if kind == ShareDocument.ORDER:
        return await _order_document(db, ctx, document_id)
    return await _quotation_document(db, ctx.studio_id, document_id)


# --- share links ---------------------------------------------------------------------------


def _share_url(token: str, kind: str | None = None) -> str:
    """Quotations, invoices and bookings open a page around the PDF (a booking's page is the family's
    wedding tracker); receipts open the PDF."""
    if kind in (ShareDocument.QUOTATION, ShareDocument.INVOICE, ShareDocument.ORDER):
        return f"{get_settings().frontend_url}/q/{token}"
    return _pdf_url(token)


def _pdf_url(token: str) -> str:
    return f"{get_settings().api_public_url.rstrip('/')}/api/v1/share/{token}"


def _share_out(link: ShareLink) -> schemas.ShareOut:
    return schemas.ShareOut(
        id=link.id,
        document_type=ShareDocument(link.document_type),
        document_id=link.document_id,
        url=_share_url(link.token, link.document_type),
        pdf_url=_pdf_url(link.token),
        created_at=link.created_at,
        expires_at=link.expires_at,
        open_count=link.open_count,
        last_opened_at=link.last_opened_at,
    )


async def _document_exists(
    db: AsyncSession, ctx: StudioContext, kind: ShareDocument, doc_id: uuid.UUID
) -> bool:
    model: Any = {
        ShareDocument.INVOICE: Invoice,
        ShareDocument.RECEIPT: Payment,
        ShareDocument.ORDER: Order,
        ShareDocument.QUOTATION: Quotation,
    }[kind]
    return bool(await db.scalar(select(model.id).where(model.id == doc_id, model.studio_id == ctx.studio_id)))


async def create_share(db: AsyncSession, ctx: StudioContext, data: schemas.ShareIn) -> schemas.ShareOut:
    """Returns the document's live link, creating one if needed (one active link per document)."""
    billing.require_manage(ctx)
    if not await _document_exists(db, ctx, data.document_type, data.document_id):
        raise NotFoundError("Document not found.")
    if data.document_type == ShareDocument.QUOTATION:
        q = await _load_quotation(db, ctx, data.document_id, lock=True)
        if _latest(q).sent_at is None:
            await _freeze_sent(db, q)
            _audit(db, ctx, "quotation.sent", q, version=_latest(q).version)
            await db.commit()
    link = await db.scalar(
        select(ShareLink).where(
            ShareLink.studio_id == ctx.studio_id,
            ShareLink.document_type == data.document_type,
            ShareLink.document_id == data.document_id,
            ShareLink.revoked_at.is_(None),
            ShareLink.expires_at > _now(),
        )
    )
    if link is None:
        link = ShareLink(
            studio_id=ctx.studio_id,
            document_type=data.document_type,
            document_id=data.document_id,
            token=secrets.token_urlsafe(16),
            created_by=ctx.user.id,
            expires_at=_now() + SHARE_TTL,
        )
        db.add(link)
        await db.flush()
        audit.record(
            db,
            "share.created",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type=data.document_type,
            entity_id=data.document_id,
        )
        await db.commit()
        await db.refresh(link)
    out = _share_out(link)
    if data.document_type == ShareDocument.QUOTATION:
        out.message = await _quote_share_message(
            db, ctx.studio, await _load_quotation(db, ctx, data.document_id), out.url
        )
    return out


async def list_shares(
    db: AsyncSession, ctx: StudioContext, kind: ShareDocument, document_id: uuid.UUID
) -> list[schemas.ShareOut]:
    billing.require_read(ctx)
    rows = await db.scalars(
        select(ShareLink)
        .where(
            ShareLink.studio_id == ctx.studio_id,
            ShareLink.document_type == kind,
            ShareLink.document_id == document_id,
            ShareLink.revoked_at.is_(None),
        )
        .order_by(ShareLink.created_at.desc())
    )
    return [_share_out(link) for link in rows]


async def revoke_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> None:
    billing.require_manage(ctx)
    result = await db.execute(
        update(ShareLink)
        .where(
            ShareLink.id == share_id,
            ShareLink.studio_id == ctx.studio_id,
            ShareLink.revoked_at.is_(None),
        )
        .values(revoked_at=_now())
    )
    if not getattr(result, "rowcount", 0):
        raise NotFoundError("Link not found.")
    audit.record(
        db,
        "share.revoked",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="share_link",
        entity_id=share_id,
    )
    await db.commit()


async def _is_member(db: AsyncSession, user_id: uuid.UUID | None, studio_id: uuid.UUID) -> bool:
    if user_id is None:
        return False
    from app.features.studios.models import Membership, MembershipStatus

    found = await db.scalar(
        select(Membership.id).where(
            Membership.user_id == user_id,
            Membership.studio_id == studio_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    )
    return found is not None


async def open_share(
    db: AsyncSession, token: str, version: int | None = None, viewer_id: uuid.UUID | None = None
) -> Document:
    """Public: resolves a share token, records the open (not when a member of the studio is the one
    looking), and renders the document."""
    link = await db.scalar(
        select(ShareLink)
        .where(ShareLink.token == token, ShareLink.revoked_at.is_(None), ShareLink.expires_at > _now())
        .with_for_update()
    )
    if link is None:
        raise NotFoundError(
            "This link has expired or was withdrawn. Ask the studio for a new one.",
            code="link_expired",
        )
    if not await _is_member(db, viewer_id, link.studio_id):
        link.open_count += 1
        link.last_opened_at = _now()
    await db.commit()
    kind = ShareDocument(link.document_type)
    if kind == ShareDocument.ORDER:
        from app.features.studios.models import Studio

        studio = await db.get_one(Studio, link.studio_id)
        return await _order_document(db, _PublicCtx(studio), link.document_id)  # type: ignore[arg-type]
    if kind == ShareDocument.INVOICE:
        return await _invoice_document(db, link.studio_id, link.document_id)
    if kind == ShareDocument.RECEIPT:
        return await _receipt_document(db, link.studio_id, link.document_id)
    # The family only ever sees versions the studio sent: the latest sent one, or a sent one by
    # number. A draft the studio is still editing never shows on the link.
    q = await _shared_quotation(db, link)
    sent = {v.version for v in q.versions if v.sent_at is not None}
    if version is None:
        version = max(sent, default=None)
    if version is None or version not in sent:
        raise NotFoundError(
            "This quotation hasn't been sent yet. Ask the studio to send it.", code="quotation_not_sent"
        )
    return await _quotation_document(db, link.studio_id, link.document_id, version)


async def _live_link(db: AsyncSession, token: str, *, lock: bool = False) -> ShareLink:
    query = select(ShareLink).where(
        ShareLink.token == token, ShareLink.revoked_at.is_(None), ShareLink.expires_at > _now()
    )
    link = await db.scalar(query.with_for_update() if lock else query)
    if link is None:
        raise NotFoundError(
            "This link has expired or was withdrawn. Ask the studio for a new one.",
            code="link_expired",
        )
    return link


async def _shared_quotation(db: AsyncSession, link: ShareLink) -> Quotation:
    q = await db.scalar(
        select(Quotation)
        .where(Quotation.id == link.document_id, Quotation.studio_id == link.studio_id)
        .options(selectinload(Quotation.versions))
    )
    if q is None or not q.versions:
        raise NotFoundError("Quotation not found.")
    return q


def _latest_sent(q: Quotation) -> QuotationVersion | None:
    sent = [v for v in q.versions if v.sent_at is not None]
    return max(sent, key=lambda v: v.version) if sent else None


async def share_info(db: AsyncSession, token: str) -> schemas.ShareInfo:
    """Public: what a share link shows, without counting an open (the PDF request counts it).

    For a quotation the family reads and accepts the latest **sent** version, never a draft the
    studio is still editing.
    """
    from app.features.studios.models import Studio

    link = await _live_link(db, token)
    studio = await db.get_one(Studio, link.studio_id)
    kind = ShareDocument(link.document_type)
    info = schemas.ShareInfo(
        document_type=kind,
        studio_name=studio.name,
        title=kind.value.capitalize(),
        pdf_url=_pdf_url(token),
        white_label=await hides_slate(db, studio),
    )
    if kind == ShareDocument.INVOICE:
        from app.core.region import format_money
        from app.features.billing.upi import pay_uri

        invoice = await db.scalar(
            select(Invoice).where(Invoice.id == link.document_id, Invoice.studio_id == studio.id)
        )
        if invoice is None:
            raise NotFoundError("Invoice not found.")
        paid = (await billing.paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
        remaining = max(0, await billing.owed_on(db, invoice) - paid)
        info.number = invoice.number
        info.title = f"Invoice {invoice.number}"
        if invoice.status == InvoiceStatus.CANCELLED:
            info.payment_summary = "Invoice cancelled"
        else:
            info.payment_summary = f"Balance due: {format_money(remaining, studio.country)}"
            if remaining:
                profile = await db.get_one(BusinessProfile, invoice.business_profile_id)
                info.bank_details = profile.bank_details
                if studio.country == "IN" and profile.upi_id:
                    info.upi_link = pay_uri(profile.upi_id, profile.name, remaining, info.title)
    if kind == ShareDocument.QUOTATION:
        q = await _shared_quotation(db, link)
        sent = _latest_sent(q)
        info.title = q.title
        info.number = q.number
        info.accepted_version = q.client_accepted_version
        info.accepted_at = q.client_accepted_at
        info.accepted_name = q.client_accepted_name
        info.comments = await _comments(db, q.id, newest_first=False)
        if sent is not None:
            info.version = sent.version
            info.pdf_url = f"{_pdf_url(token)}?version={sent.version}"
            info.valid_until = q.valid_until
            info.expired = is_expired(q, _studio_today(studio))
            info.can_accept = q.client_accepted_version != sent.version and not info.expired
            from app.features.billing import web_quote

            if await web_quote.allowed(db, studio.id, q):
                info.web_quote = await web_quote.build(db, studio.id, sent, token)
    if kind in (ShareDocument.ORDER, ShareDocument.QUOTATION):
        from app.features.billing import plan

        order = await plan.linked_order(db, link)
        if order is not None:
            info.tracking = await plan.tracking(db, link, order)
            if kind == ShareDocument.ORDER:
                info.title = order.title
                info.number = order.number
    return info


async def share_cover(db: AsyncSession, token: str) -> bytes:
    """Public: the cover photo of the web quote a quotation link shows."""
    from app.features.billing import web_quote

    link = await _live_link(db, token)
    if ShareDocument(link.document_type) != ShareDocument.QUOTATION:
        raise NotFoundError("Not found.")
    q = await _shared_quotation(db, link)
    sent = _latest_sent(q)
    image = (
        await web_quote.cover(db, link.studio_id, sent)
        if sent is not None and await web_quote.allowed(db, link.studio_id, q)
        else None
    )
    if image is None:
        raise NotFoundError("Not found.")
    return image


async def tracked_file(
    db: AsyncSession, token: str, kind: str, doc_id: uuid.UUID | None, viewer_id: uuid.UUID | None
) -> Document:
    """Public: a document of the booking a tracking link follows (its quotation, booking summary,
    issued invoices and receipts). Anything that isn't that booking's is not found."""
    from app.features.billing import plan
    from app.features.studios.models import Studio

    link = await _live_link(db, token)
    order = await plan.linked_order(db, link)
    if order is None:
        raise NotFoundError("Document not found.")
    if not await _is_member(db, viewer_id, link.studio_id):
        link.last_opened_at = _now()
        await db.commit()
    studio_id = link.studio_id
    if kind == "booking":
        studio = await db.get_one(Studio, studio_id)
        return await _order_document(db, _PublicCtx(studio), order.id)  # type: ignore[arg-type]
    if kind == "quotation":
        q = await db.scalar(
            select(Quotation)
            .where(Quotation.order_id == order.id, Quotation.studio_id == studio_id)
            .options(selectinload(Quotation.versions))
        )
        version = plan._quote_version(q) if q is not None else None
        if q is None or version is None:
            raise NotFoundError("Document not found.")
        return await _quotation_document(db, studio_id, q.id, version)
    if kind == "invoice" and doc_id is not None:
        found = await db.scalar(
            select(Invoice.id).where(
                Invoice.id == doc_id,
                Invoice.studio_id == studio_id,
                Invoice.order_id == order.id,
                Invoice.status == InvoiceStatus.ISSUED,
            )
        )
        if found is not None:
            return await _invoice_document(db, studio_id, doc_id)
    if kind == "receipt" and doc_id is not None:
        found = await db.scalar(
            select(Payment.id).where(
                Payment.id == doc_id,
                Payment.studio_id == studio_id,
                Payment.order_id == order.id,
                Payment.voided_at.is_(None),
            )
        )
        if found is not None:
            return await _receipt_document(db, studio_id, doc_id)
    raise NotFoundError("Document not found.")


async def accept_share(db: AsyncSession, token: str, name: str) -> schemas.ShareInfo:
    """Public: the family accepts the latest version the studio sent. It records who and when and
    tells the studio; the studio still marks the booking as booked. Drafts can't be accepted."""
    from app.features.notifications.service import notify

    link = await _live_link(db, token, lock=True)
    if link.document_type != ShareDocument.QUOTATION:
        raise UnprocessableError("Only quotations can be accepted.", code="not_a_quotation")
    q = await _shared_quotation(db, link)
    sent = _latest_sent(q)
    if sent is None:
        raise ConflictError(
            "This quotation hasn't been sent yet. Ask the studio to send it first.", code="quotation_not_sent"
        )
    if is_expired(q, _studio_today(await db.get_one(Studio, q.studio_id))):
        raise ConflictError("This quote has expired. Ask the studio to renew it.", code="quotation_expired")
    if q.client_accepted_version != sent.version:
        q.client_accepted_version = sent.version
        q.client_accepted_at = _now()
        q.client_accepted_name = name
        audit.record(
            db,
            "quotation.client_accepted",
            actor_user_id=None,
            studio_id=q.studio_id,
            entity_type="quotation",
            entity_id=q.id,
            data={"version": sent.version, "name": name},
        )
        notify(
            db,
            q.studio_id,
            "quotation_accepted",
            f"{name} accepted {q.title}"[:160],
            f"Version {sent.version}. Mark the booking as booked when the advance comes in.",
            f"/bookings/{q.order_id}" if q.order_id else "/billing",
        )
        await db.commit()
    return await share_info(db, token)


async def _comments(
    db: AsyncSession, quotation_id: uuid.UUID, *, newest_first: bool
) -> list[schemas.QuoteCommentOut]:
    order = QuotationComment.created_at.desc() if newest_first else QuotationComment.created_at
    rows = await db.scalars(
        select(QuotationComment)
        .where(QuotationComment.quotation_id == quotation_id)
        .order_by(order)
        .limit(200)
    )
    return [
        schemas.QuoteCommentOut(id=c.id, version=c.version, name=c.name, body=c.body, created_at=c.created_at)
        for c in rows
    ]


async def comment_share(db: AsyncSession, token: str, data: schemas.QuoteCommentIn) -> schemas.ShareInfo:
    """Public: the family asks for changes to the sent quotation. The studio is told; it answers
    by sending a new version (which the family can then accept)."""
    from app.features.notifications.service import notify

    link = await _live_link(db, token)
    if link.document_type != ShareDocument.QUOTATION:
        raise UnprocessableError("Only quotations take comments.", code="not_a_quotation")
    q = await _shared_quotation(db, link)
    sent = _latest_sent(q)
    if sent is None:
        raise ConflictError(
            "This quotation hasn't been sent yet. Ask the studio to send it first.", code="quotation_not_sent"
        )
    db.add(
        QuotationComment(
            studio_id=q.studio_id, quotation_id=q.id, version=sent.version, name=data.name, body=data.body
        )
    )
    notify(
        db,
        q.studio_id,
        "quotation_comment",
        f"{data.name} asked for changes to {q.title}"[:160],
        data.body[:300],
        f"/bookings/{q.order_id}?tab=money" if q.order_id else "/billing",
    )
    await db.commit()
    return await share_info(db, token)


async def agree(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, version: int
) -> schemas.QuotationOut:
    """The studio's final word: fixes a sent version as the agreed quotation (usually the one the
    family accepted). Marking the booking as booked keeps this choice."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id)
    chosen = next((v for v in q.versions if v.version == version), None)
    if chosen is None or chosen.sent_at is None:
        raise UnprocessableError("Only a version you sent can be the agreed one.", code="quotation_not_sent")
    q.accepted_version = version
    _audit(db, ctx, "quotation.agreed", q, version=version)
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


class _PublicCtx:
    """Minimal studio context for rendering a shared booking summary without a signed-in user."""

    def __init__(self, studio: object) -> None:
        self.studio = studio

    @property
    def studio_id(self) -> uuid.UUID:
        return self.studio.id  # type: ignore[attr-defined, no-any-return]


async def payment_reminder(
    db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID
) -> schemas.ReminderOut:
    """A polite WhatsApp nudge for an unpaid balance: the invoice link (its PDF carries the UPI QR)
    and, in India, the UPI ID. The studio sends it from its own WhatsApp, so it costs nothing."""
    from urllib.parse import quote

    from app.core.region import format_money
    from app.features.studios.models import Studio

    billing.require_manage(ctx)
    inv = await db.scalar(select(Invoice).where(Invoice.id == invoice_id, Invoice.studio_id == ctx.studio_id))
    if inv is None:
        raise NotFoundError("Invoice not found.")
    balance = await billing.owed_on(db, inv) - (await billing.paid_by_invoice(db, [inv.id])).get(inv.id, 0)
    if inv.status == InvoiceStatus.CANCELLED or balance <= 0:
        raise ConflictError("Nothing is due on this invoice.", code="nothing_due")
    client = await db.get_one(Client, inv.client_id)
    profile = await db.get_one(BusinessProfile, inv.business_profile_id)
    studio = await db.get_one(Studio, ctx.studio_id)
    share = await create_share(
        db, ctx, schemas.ShareIn(document_type=ShareDocument.INVOICE, document_id=inv.id)
    )
    first = (client.full_name or "").split(" ")[0] or "there"
    amount = format_money(balance, studio.country)
    lines = [
        f"Hi {first}, a gentle reminder from {profile.name}: {amount} is due on invoice {inv.number}.",
        f"View the invoice: {share.url}",
    ]
    if profile.upi_id and studio.country == "IN":
        lines.append(f"Pay by UPI to {profile.upi_id}, or scan the QR on the invoice.")
    lines.append("Thank you!")
    message = "\n".join(lines)
    digits = "".join(ch for ch in (client.phone or "") if ch.isdigit())
    whatsapp_url = (
        f"https://wa.me/{digits}?text={quote(message)}" if digits else f"https://wa.me/?text={quote(message)}"
    )
    audit.record(
        db,
        "invoice.reminder",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invoice",
        entity_id=inv.id,
    )
    await db.commit()
    return schemas.ReminderOut(
        message=message, whatsapp_url=whatsapp_url, share_url=share.url, balance_paise=balance
    )


# --- WhatsApp text, validity and copying (Q4, Q9, Q12) ----------------------------------------


def _wa_money(paise: int, country: str) -> str:
    """Money as a WhatsApp message shows it ("₹2,50,000")."""
    from app.core.region import format_money
    from app.features.billing import web_quote

    return web_quote._money(format_money(paise, country), country)


def _first_name(name: str | None) -> str:
    return (name or "").strip().split(" ")[0] or "there"


def _wa_link(phone: str | None, message: str) -> str:
    from urllib.parse import quote

    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    return (
        f"https://wa.me/{digits}?text={quote(message)}" if digits else f"https://wa.me/?text={quote(message)}"
    )


def quote_message_lines(
    content: schemas.QuoteContent, display: schemas.PriceDisplay, country: str
) -> list[str]:
    """The price lines of a quotation's WhatsApp text: every price when itemised, else the total."""
    from app.core.region import format_rate

    totals = quote_totals(content)
    lines: list[str] = []
    if display == "itemised":
        if content.pricing == "per_function":
            for p in content.programs:
                if p.included:
                    lines.append(f"- {p.name}: included")
                elif p.price_paise:
                    lines.append(f"- {p.name}: {_wa_money(p.price_paise, country)}")
        else:
            lines.append(f"- Package: {_wa_money(totals.package_paise, country)}")
        if totals.discount_paise:
            lines.append(f"- Discount: -{_wa_money(totals.discount_paise, country)}")
        for a in content.add_ons:
            if a.included and a.amount_paise:
                lines.append(f"- {a.name}: {_wa_money(a.amount_paise, country)}")
        if content.tax_mode == TaxMode.EXCLUSIVE and content.gst_rate and totals.gst_paise:
            tax = "GST" if region_of(country).gst else "Tax"
            lines.append(f"- {tax} {format_rate(content.gst_rate)}%: {_wa_money(totals.gst_paise, country)}")
    lines.append(f"Total: {_wa_money(totals.total_paise, country)}")
    return lines


async def _quote_share_message(db: AsyncSession, studio: Studio, q: Quotation, url: str) -> str:
    """What the studio sends with the quotation link: a greeting, the prices as the quotation shows
    them (itemised or total only), the validity and the link."""
    client = await db.get_one(Client, q.client_id)
    sent = _latest_sent(q)
    content = _content_of(sent) if sent is not None else None
    lines = [f"Hi {_first_name(client.full_name)}, here is your quotation from {studio.name}: {q.title}."]
    if content is not None:
        lines += quote_message_lines(content, price_display(content, studio), studio.country)
    if q.valid_until:
        lines.append(f"Valid until {pdf.fmt_date(q.valid_until)}.")
    lines.append(f"View and accept it here: {url}")
    return "\n".join(lines)


async def extend_quotation(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, data: schemas.QuotationExtendIn
) -> schemas.QuotationOut:
    """Gives the family more time to accept the sent quotation (also after it expired)."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id, lock=True)
    if _latest_sent(q) is None:
        raise UnprocessableError(
            "Send the quotation first; a draft's validity is set in the quotation maker.",
            code="quotation_not_sent",
        )
    if data.valid_until < _studio_today(ctx.studio):
        raise UnprocessableError("Choose today or a later date.", code="invalid_valid_until")
    old = q.valid_until
    q.valid_until = data.valid_until
    q.expiry_reminded_on = None
    q.updated_at = _now()
    _audit(
        db,
        ctx,
        "quotation.extended",
        q,
        valid_until=data.valid_until.isoformat(),
        previous=old.isoformat() if old else None,
    )
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def expiry_nudge(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID
) -> schemas.QuoteNudgeOut:
    """A friendly WhatsApp reminder to the family that the quotation is about to expire (or has),
    sent from the studio's own WhatsApp, so it costs nothing."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id)
    if _latest_sent(q) is None:
        raise ConflictError("Send the quotation first.", code="quotation_not_sent")
    client = await db.get_one(Client, q.client_id)
    share = await create_share(
        db, ctx, schemas.ShareIn(document_type=ShareDocument.QUOTATION, document_id=q.id)
    )
    if q.valid_until and q.valid_until < _studio_today(ctx.studio):
        when = f"expired on {pdf.fmt_date(q.valid_until)}. Tell us if you'd like it renewed"
    elif q.valid_until:
        when = f"is valid until {pdf.fmt_date(q.valid_until)}"
    else:
        when = "is waiting for you"
    message = "\n".join(
        [
            f"Hi {_first_name(client.full_name)}, a gentle reminder from {ctx.studio.name}: "
            f"your quotation {q.title} {when}.",
            f"View and accept it here: {share.url}",
            "Happy to answer any questions. Thank you!",
        ]
    )
    _audit(db, ctx, "quotation.reminder", q)
    await db.commit()
    return schemas.QuoteNudgeOut(
        message=message,
        whatsapp_url=_wa_link(client.phone, message),
        share_url=share.url,
        valid_until=q.valid_until,
    )


async def expiry_reminders(db: AsyncSession, now: datetime | None = None) -> int:
    """Hourly: tells the studio two days before a sent quotation expires unaccepted. Once per
    validity date (extending it allows another reminder). The studio sends the WhatsApp itself."""
    from app.features.notifications.service import notify

    now = now or _now()
    utc_today = now.date()
    rows = await db.scalars(
        select(Quotation)
        .where(
            Quotation.valid_until.is_not(None),
            Quotation.valid_until >= utc_today - timedelta(days=1),
            Quotation.valid_until <= utc_today + timedelta(days=3),
            Quotation.accepted_version.is_(None),
            Quotation.expiry_reminded_on.is_(None) | (Quotation.expiry_reminded_on != Quotation.valid_until),
        )
        .options(selectinload(Quotation.versions))
        .limit(500)
    )
    reminded = 0
    for q in list(rows):
        studio = await db.get_one(Studio, q.studio_id)
        try:
            today = now.astimezone(ZoneInfo(studio.timezone)).date()
        except Exception:  # an unknown zone falls back to UTC
            today = utc_today
        assert q.valid_until is not None
        days = (q.valid_until - today).days
        latest = _latest_sent(q)
        if latest is None or not 0 <= days <= 2 or q.client_accepted_version == latest.version:
            continue
        when = {0: "today", 1: "tomorrow"}.get(days, f"on {pdf.fmt_date(q.valid_until)}")
        notify(
            db,
            q.studio_id,
            "quotation_expiring",
            f"{q.title} expires {when}",
            "The family hasn't accepted it yet. Send them a reminder on WhatsApp (a message is "
            "ready on the booking's Money tab), or extend the date.",
            f"/bookings/{q.order_id}?tab=money" if q.order_id else "/billing",
        )
        q.expiry_reminded_on = q.valid_until
        reminded += 1
    await db.commit()
    return reminded


async def duplicate_quotation(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, data: schemas.QuotationDuplicateIn
) -> schemas.QuotationOut:
    """Copies a quotation into another booking as a new draft: its packages, prices, add-ons,
    design, notes and terms, with the target booking's functions, dates and names. Nothing about
    sending, the family's comments or acceptance is copied."""
    billing.require_manage(ctx)
    source = await _load_quotation(db, ctx, quotation_id)  # 404 for another studio's
    booking = await _booking(db, ctx.studio_id, data.order_id)
    if booking is None:
        raise NotFoundError("Booking not found.")
    existing = await _order_quotation(db, ctx, data.order_id)
    if existing is not None and existing.id == source.id:
        raise UnprocessableError("Choose a different booking to copy into.", code="same_booking")
    if existing is not None:
        latest = _latest(existing)
        if latest.kind == QuoteKind.BUILT and latest.sent_at is None:
            raise ConflictError(
                "That booking already has a draft quotation. Edit it there, or send it first.",
                code="quotation_draft_open",
            )
    content = await _copied_content(db, ctx, source.id, await _starting_content(db, ctx, booking))
    totals = quote_totals(content)
    version = QuotationVersion(
        kind=QuoteKind.BUILT,
        content=content.model_dump(mode="json"),
        total_paise=totals.total_paise,
        uploaded_by=ctx.user.id,
        booking_stamp=booking.stamp,
        note=f"Copied from {source.number or source.title}"[:300],
    )
    if existing is None:
        profile = await billing.default_profile(db, ctx)
        q = Quotation(
            studio_id=ctx.studio_id,
            client_id=booking.order.client_id,
            order_id=booking.order.id,
            number=await billing.next_quote_number(db, profile.id),
            title=content.title,
            amount_paise=totals.total_paise or None,
        )
        version.version = 1
        q.versions = [version]
        db.add(q)
        await db.flush()
    else:
        q = existing
        version.version = _latest(q).version + 1
        q.versions.append(version)
        q.updated_at = _now()
    _audit(db, ctx, "quotation.duplicated", q, source_id=str(source.id), version=version.version)
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))
