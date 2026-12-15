"""An opt-in studio check-in. Each condition is an indexed existence query."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Capability
from app.features.assistant.schemas import CheckInItem
from app.features.bookings.deliverables import Deliverable
from app.features.clients.service import studio_today
from app.features.crm.models import Lead, Task
from app.features.studios.dependencies import StudioContext


async def check_in(db: AsyncSession, ctx: StudioContext) -> list[CheckInItem]:
    items: list[CheckInItem] = []
    if ctx.can(Capability.CLIENTS_READ):
        if await db.scalar(
            select(Task.id)
            .where(Task.studio_id == ctx.studio_id, Task.done_at.is_(None), Task.due_at < datetime.now(UTC))
            .limit(1)
        ):
            items.append(CheckInItem(label="Overdue tasks", prompt="List open tasks", href="/tasks"))
        if await db.scalar(
            select(Lead.id).where(Lead.studio_id == ctx.studio_id, Lead.status == "new").limit(1)
        ):
            items.append(
                CheckInItem(label="New enquiries to review", prompt="Show recent leads", href="/leads")
            )
    deliveries = select(Deliverable.id).where(
        Deliverable.studio_id == ctx.studio_id,
        Deliverable.due_on < studio_today(ctx),
        Deliverable.status.not_in(("ready", "delivered")),
    )
    if not ctx.can(Capability.BOOKINGS_READ_ALL):
        if not ctx.can(Capability.BOOKINGS_READ_ASSIGNED):
            return items
        deliveries = deliveries.where(Deliverable.assignee_membership_id == ctx.membership.id)
    if await db.scalar(deliveries.limit(1)):
        items.append(
            CheckInItem(label="Overdue deliveries", prompt="Show pending deliverables", href="/bookings")
        )
    return items
