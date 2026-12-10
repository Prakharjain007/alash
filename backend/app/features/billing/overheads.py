"""The studio's own expense categories and its fixed monthly overheads (R6).

Built-in categories are the `ExpenseCategory` values; a studio adds its own (saved as "other" on the
expense, with a link to the custom one). Overheads are fixed monthly costs (rent, software, a salary)
that the studio-level P&L counts each month between their first and last month, without anyone
recording them as expenses every month.
"""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.features.audit import service as audit
from app.features.billing import service as billing
from app.features.billing.models import CustomExpenseCategory, ExpenseCategory, Overhead
from app.features.studios.dependencies import StudioContext

MAX_CATEGORIES = 50
MAX_OVERHEADS = 100

CATEGORY_LABELS: dict[str, str] = {
    ExpenseCategory.CREW: "Crew",
    ExpenseCategory.TEAM: "Team",
    ExpenseCategory.TRAVEL: "Travel",
    ExpenseCategory.FOOD: "Food",
    ExpenseCategory.EQUIPMENT: "Equipment",
    ExpenseCategory.PRINTING: "Printing and albums",
    ExpenseCategory.OFFICE: "Office",
    ExpenseCategory.RENT: "Rent",
    ExpenseCategory.SOFTWARE: "Software",
    ExpenseCategory.MARKETING: "Marketing",
    ExpenseCategory.OTHER: "Other",
}

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class ExpenseCategoryIn(BaseModel):
    name: Name


class ExpenseCategoryOut(BaseModel):
    id: uuid.UUID
    name: str


class OverheadIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    category: ExpenseCategory = ExpenseCategory.OTHER
    custom_category_id: uuid.UUID | None = None
    amount_paise: Annotated[int, Field(gt=0, le=100_000_000_00, description="Per month")]
    starts_on: date = Field(description="Any day in the first month counted")
    ends_on: date | None = Field(
        default=None, description="Any day in the last month counted; empty = ongoing"
    )

    @model_validator(mode="after")
    def _months(self) -> OverheadIn:
        self.starts_on = self.starts_on.replace(day=1)
        if self.ends_on is not None:
            self.ends_on = self.ends_on.replace(day=1)
            if self.ends_on < self.starts_on:
                raise ValueError("The last month is before the first month")
        if self.custom_category_id is not None:
            self.category = ExpenseCategory.OTHER
        return self


class OverheadOut(BaseModel):
    id: uuid.UUID
    name: str
    category: ExpenseCategory
    custom_category_id: uuid.UUID | None
    custom_category_name: str | None
    amount_paise: int
    starts_on: date
    ends_on: date | None


# --- categories -------------------------------------------------------------------------------


async def get_category(db: AsyncSession, ctx: StudioContext, category_id: uuid.UUID) -> CustomExpenseCategory:
    found = await db.scalar(
        select(CustomExpenseCategory).where(
            CustomExpenseCategory.id == category_id, CustomExpenseCategory.studio_id == ctx.studio_id
        )
    )
    if found is None:
        raise NotFoundError("Category not found.", code="expense_category_not_found")
    return found


async def category_names(db: AsyncSession, studio_id: uuid.UUID) -> dict[uuid.UUID, str]:
    """Every custom category, archived ones included (old expenses still point at them)."""
    rows = await db.execute(
        select(CustomExpenseCategory.id, CustomExpenseCategory.name).where(
            CustomExpenseCategory.studio_id == studio_id
        )
    )
    return {cid: name for cid, name in rows}


async def list_categories(db: AsyncSession, ctx: StudioContext) -> list[ExpenseCategoryOut]:
    billing.require_read(ctx)
    rows = await db.scalars(
        select(CustomExpenseCategory)
        .where(CustomExpenseCategory.studio_id == ctx.studio_id, CustomExpenseCategory.archived.is_(False))
        .order_by(func.lower(CustomExpenseCategory.name))
    )
    return [ExpenseCategoryOut(id=c.id, name=c.name) for c in rows]


async def save_category(
    db: AsyncSession, ctx: StudioContext, data: ExpenseCategoryIn, category_id: uuid.UUID | None = None
) -> ExpenseCategoryOut:
    billing.require_manage(ctx)
    if data.name.lower() in {v.lower() for v in CATEGORY_LABELS.values()} | {
        v.value for v in ExpenseCategory
    }:
        raise ConflictError("That category is already built in.", code="expense_category_exists")
    same = await db.scalar(
        select(CustomExpenseCategory).where(
            CustomExpenseCategory.studio_id == ctx.studio_id,
            func.lower(CustomExpenseCategory.name) == data.name.lower(),
        )
    )
    if category_id is None:
        if same is not None and not same.archived:
            raise ConflictError("You already have a category with this name.", code="expense_category_exists")
        if same is None:
            count = await db.scalar(
                select(func.count()).where(
                    CustomExpenseCategory.studio_id == ctx.studio_id,
                    CustomExpenseCategory.archived.is_(False),
                )
            )
            if (count or 0) >= MAX_CATEGORIES:
                raise ConflictError(
                    f"You can have up to {MAX_CATEGORIES} categories of your own.",
                    code="expense_category_limit",
                )
        category = same or CustomExpenseCategory(studio_id=ctx.studio_id)
        if same is None:
            db.add(category)
    else:
        category = await get_category(db, ctx, category_id)
        if same is not None and same.id != category.id:
            raise ConflictError("You already have a category with this name.", code="expense_category_exists")
    category.name = data.name
    category.archived = False
    await db.flush()
    audit.record(
        db,
        "expense_category.saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="expense_category",
        entity_id=category.id,
    )
    await db.commit()
    return ExpenseCategoryOut(id=category.id, name=category.name)


async def archive_category(db: AsyncSession, ctx: StudioContext, category_id: uuid.UUID) -> None:
    """Hides the category from pickers; past expenses and overheads keep it."""
    billing.require_manage(ctx)
    category = await get_category(db, ctx, category_id)
    category.archived = True
    audit.record(
        db,
        "expense_category.archived",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="expense_category",
        entity_id=category.id,
    )
    await db.commit()


# --- overheads --------------------------------------------------------------------------------


def _overhead_out(o: Overhead, names: dict[uuid.UUID, str]) -> OverheadOut:
    return OverheadOut(
        id=o.id,
        name=o.name,
        category=ExpenseCategory(o.category),
        custom_category_id=o.custom_category_id,
        custom_category_name=names.get(o.custom_category_id) if o.custom_category_id else None,
        amount_paise=o.amount_paise,
        starts_on=o.starts_on,
        ends_on=o.ends_on,
    )


async def all_overheads(db: AsyncSession, studio_id: uuid.UUID) -> list[Overhead]:
    return list(
        await db.scalars(
            select(Overhead)
            .where(Overhead.studio_id == studio_id)
            .order_by(Overhead.starts_on, func.lower(Overhead.name))
        )
    )


async def list_overheads(db: AsyncSession, ctx: StudioContext) -> list[OverheadOut]:
    billing.require_read(ctx)
    names = await category_names(db, ctx.studio_id)
    return [_overhead_out(o, names) for o in await all_overheads(db, ctx.studio_id)]


async def _get_overhead(db: AsyncSession, ctx: StudioContext, overhead_id: uuid.UUID) -> Overhead:
    found = await db.scalar(
        select(Overhead).where(Overhead.id == overhead_id, Overhead.studio_id == ctx.studio_id)
    )
    if found is None:
        raise NotFoundError("Overhead not found.", code="overhead_not_found")
    return found


async def save_overhead(
    db: AsyncSession, ctx: StudioContext, data: OverheadIn, overhead_id: uuid.UUID | None = None
) -> OverheadOut:
    billing.require_manage(ctx)
    if data.custom_category_id is not None:
        await get_category(db, ctx, data.custom_category_id)
    if overhead_id is None:
        count = await db.scalar(select(func.count()).where(Overhead.studio_id == ctx.studio_id))
        if (count or 0) >= MAX_OVERHEADS:
            raise ConflictError(f"You can have up to {MAX_OVERHEADS} overheads.", code="overhead_limit")
        overhead = Overhead(studio_id=ctx.studio_id)
        db.add(overhead)
    else:
        overhead = await _get_overhead(db, ctx, overhead_id)
    for field, value in data.model_dump().items():
        setattr(overhead, field, value)
    await db.flush()
    audit.record(
        db,
        "overhead.saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="overhead",
        entity_id=overhead.id,
    )
    await db.commit()
    return _overhead_out(overhead, await category_names(db, ctx.studio_id))


async def delete_overhead(db: AsyncSession, ctx: StudioContext, overhead_id: uuid.UUID) -> None:
    """Removes it from every month. To stop it from a month on, set its last month instead."""
    billing.require_manage(ctx)
    overhead = await _get_overhead(db, ctx, overhead_id)
    await db.delete(overhead)
    audit.record(
        db,
        "overhead.deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="overhead",
        entity_id=overhead_id,
    )
    await db.commit()
