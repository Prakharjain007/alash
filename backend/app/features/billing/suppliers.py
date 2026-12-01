"""Suppliers: who the studio buys from, with this month's and lifetime spend from expenses."""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.features.audit import service as audit
from app.features.billing import gst
from app.features.billing import service as billing
from app.features.billing.models import Expense, Supplier
from app.features.studios.dependencies import StudioContext

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


class SupplierIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None
    gstin: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=15)] | None = (
        None
    )
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v: str | None) -> str | None:
        if v and not gst.valid_gstin(v, None):
            raise ValueError("Enter a valid 15-character GSTIN")
        return v or None


class SupplierOut(BaseModel):
    id: uuid.UUID
    name: str
    category: str | None
    phone: str | None
    gstin: str | None
    notes: str | None
    bills: int
    this_month_paise: int = Field(description="Spent with them this calendar month")
    lifetime_paise: int
    gst_paise: int = Field(description="GST on their bills, all time")


async def _spend(
    db: AsyncSession, studio_id: uuid.UUID, today: date
) -> dict[uuid.UUID, tuple[int, int, int, int]]:
    month_start = today.replace(day=1)
    rows = await db.execute(
        select(
            Expense.supplier_id,
            func.count(),
            func.coalesce(func.sum(Expense.amount_paise).filter(Expense.spent_on >= month_start), 0),
            func.coalesce(func.sum(Expense.amount_paise), 0),
            func.coalesce(func.sum(Expense.gst_paise), 0),
        )
        .where(Expense.studio_id == studio_id, Expense.supplier_id.is_not(None))
        .group_by(Expense.supplier_id)
    )
    return {sid: (int(n), int(m), int(t), int(g)) for sid, n, m, t, g in rows if sid is not None}


def _out(s: Supplier, spend: tuple[int, int, int, int]) -> SupplierOut:
    bills, month, total, tax = spend
    return SupplierOut(
        id=s.id,
        name=s.name,
        category=s.category,
        phone=s.phone,
        gstin=s.gstin,
        notes=s.notes,
        bills=bills,
        this_month_paise=month,
        lifetime_paise=total,
        gst_paise=tax,
    )


async def list_suppliers(db: AsyncSession, ctx: StudioContext) -> list[SupplierOut]:
    billing.require_read(ctx)
    spend = await _spend(db, ctx.studio_id, date.today())
    rows = await db.scalars(
        select(Supplier)
        .where(Supplier.studio_id == ctx.studio_id, Supplier.archived.is_(False))
        .order_by(func.lower(Supplier.name))
    )
    return [_out(s, spend.get(s.id, (0, 0, 0, 0))) for s in rows]


async def get_supplier(db: AsyncSession, ctx: StudioContext, supplier_id: uuid.UUID) -> Supplier:
    found = await db.scalar(
        select(Supplier).where(Supplier.id == supplier_id, Supplier.studio_id == ctx.studio_id)
    )
    if found is None:
        raise NotFoundError("Supplier not found.", code="supplier_not_found")
    return found


async def save_supplier(
    db: AsyncSession, ctx: StudioContext, data: SupplierIn, supplier_id: uuid.UUID | None = None
) -> SupplierOut:
    billing.require_manage(ctx)
    same = await db.scalar(
        select(Supplier).where(
            Supplier.studio_id == ctx.studio_id, func.lower(Supplier.name) == data.name.lower()
        )
    )
    if supplier_id is None:
        if same is not None and not same.archived:
            raise ConflictError("You already have a supplier with this name.", code="supplier_exists")
        supplier = same or Supplier(studio_id=ctx.studio_id)
        if same is None:
            db.add(supplier)
    else:
        supplier = await get_supplier(db, ctx, supplier_id)
        if same is not None and same.id != supplier.id:
            raise ConflictError("You already have a supplier with this name.", code="supplier_exists")
    for field, value in data.model_dump().items():
        setattr(supplier, field, value)
    supplier.archived = False
    await db.flush()
    audit.record(
        db,
        "supplier.saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="supplier",
        entity_id=supplier.id,
    )
    await db.commit()
    spend = await _spend(db, ctx.studio_id, date.today())
    return _out(supplier, spend.get(supplier.id, (0, 0, 0, 0)))


async def archive_supplier(db: AsyncSession, ctx: StudioContext, supplier_id: uuid.UUID) -> None:
    """Hides the supplier from lists; past expenses keep pointing at them."""
    billing.require_manage(ctx)
    supplier = await get_supplier(db, ctx, supplier_id)
    supplier.archived = True
    audit.record(
        db,
        "supplier.archived",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="supplier",
        entity_id=supplier.id,
    )
    await db.commit()


async def check_expense_supplier(
    db: AsyncSession, ctx: StudioContext, supplier_id: uuid.UUID | None, amount: int, tax: int
) -> None:
    if supplier_id is not None:
        await get_supplier(db, ctx, supplier_id)
    if tax > amount:
        raise UnprocessableError("The GST can't be more than the bill amount.", code="gst_over_amount")
