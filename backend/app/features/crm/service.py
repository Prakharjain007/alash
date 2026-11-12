"""CRM: tasks with reminders, and leads from Enquire buttons (galleries, guest app)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.database.session import session_factory
from app.features.audit import service as audit
from app.features.auth.schemas import Phone
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.crm.models import Lead, Task
from app.features.notifications.service import notify, send
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, Studio


def _now() -> datetime:
    return datetime.now(UTC)


class TaskIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    notes: Annotated[str, StringConstraints(max_length=5000)] | None = None
    due_at: datetime | None = None
    remind: bool = True
    client_id: uuid.UUID | None = None
    order_id: uuid.UUID | None = None
    assignee_membership_id: uuid.UUID | None = None
    done: bool = False


class TaskOut(BaseModel):
    id: uuid.UUID
    title: str
    notes: str | None
    due_at: datetime | None
    remind: bool
    done: bool
    client_id: uuid.UUID | None
    client_name: str | None
    order_id: uuid.UUID | None
    order_title: str | None
    assignee_membership_id: uuid.UUID | None
    overdue: bool


class EnquiryIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    phone: Phone | None = None
    email: EmailStr | None = None
    event_date: date | None = Field(default=None, description="The event the visitor is asking about")
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None


class LeadOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    event_date: str | None
    message: str | None
    source: str
    status: str
    client_id: uuid.UUID | None
    created_at: datetime


class LeadUpdate(BaseModel):
    status: Literal["new", "contacted", "converted", "closed"]


# --- tasks ---------------------------------------------------------------------------------


async def _task_out(db: AsyncSession, t: Task) -> TaskOut:
    client = (
        await db.scalar(select(Client.full_name).where(Client.id == t.client_id)) if t.client_id else None
    )
    order = await db.scalar(select(Order.title).where(Order.id == t.order_id)) if t.order_id else None
    return TaskOut(
        id=t.id,
        title=t.title,
        notes=t.notes,
        due_at=t.due_at,
        remind=t.remind,
        done=t.done_at is not None,
        client_id=t.client_id,
        client_name=client,
        order_id=t.order_id,
        order_title=order,
        assignee_membership_id=t.assignee_membership_id,
        overdue=bool(t.due_at and t.done_at is None and t.due_at < _now()),
    )


async def _validate(db: AsyncSession, ctx: StudioContext, data: TaskIn) -> None:
    if data.client_id and not await db.scalar(
        select(Client.id).where(Client.id == data.client_id, Client.studio_id == ctx.studio_id)
    ):
        raise UnprocessableError("Client not found.", code="invalid_client")
    if data.order_id and not await db.scalar(
        select(Order.id).where(Order.id == data.order_id, Order.studio_id == ctx.studio_id)
    ):
        raise UnprocessableError("Booking not found.", code="invalid_order")
    if data.assignee_membership_id and not await db.scalar(
        select(Membership.id).where(
            Membership.id == data.assignee_membership_id, Membership.studio_id == ctx.studio_id
        )
    ):
        raise UnprocessableError("Team member not found.", code="invalid_staff")


async def list_tasks(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    client_id: uuid.UUID | None,
    order_id: uuid.UUID | None,
    include_done: bool,
) -> list[TaskOut]:
    ctx.require(Capability.CLIENTS_READ)
    query = select(Task).where(Task.studio_id == ctx.studio_id)
    if client_id:
        query = query.where(Task.client_id == client_id)
    if order_id:
        query = query.where(Task.order_id == order_id)
    if not include_done:
        query = query.where(Task.done_at.is_(None))
    rows = await db.scalars(
        query.order_by(Task.done_at.is_not(None), Task.due_at.asc().nulls_last()).limit(500)
    )
    return [await _task_out(db, t) for t in rows]


async def save_task(
    db: AsyncSession, ctx: StudioContext, data: TaskIn, task_id: uuid.UUID | None = None
) -> TaskOut:
    ctx.require(Capability.CLIENTS_WRITE)
    await _validate(db, ctx, data)
    task: Task | None
    if task_id is None:
        task = Task(studio_id=ctx.studio_id, created_by=ctx.user.id)
        db.add(task)
    else:
        task = await db.scalar(select(Task).where(Task.id == task_id, Task.studio_id == ctx.studio_id))
        if task is None:
            raise NotFoundError("Task not found.")
    for field in (
        "title",
        "notes",
        "due_at",
        "remind",
        "client_id",
        "order_id",
        "assignee_membership_id",
    ):
        new = getattr(data, field)
        if field == "due_at" and new != task.due_at:
            task.reminded_at = None
        setattr(task, field, new)
    task.done_at = (task.done_at or _now()) if data.done else None
    await db.commit()
    await db.refresh(task)
    return await _task_out(db, task)


async def delete_task(db: AsyncSession, ctx: StudioContext, task_id: uuid.UUID) -> None:
    ctx.require(Capability.CLIENTS_WRITE)
    task = await db.scalar(select(Task).where(Task.id == task_id, Task.studio_id == ctx.studio_id))
    if task is None:
        raise NotFoundError("Task not found.")
    await db.delete(task)
    await db.commit()


async def task_reminders(now: datetime | None = None) -> int:
    """In-app reminder when a task falls due within the next hour."""
    now = now or _now()
    count = 0
    async with session_factory()() as db:
        due = list(
            await db.scalars(
                select(Task).where(
                    Task.remind.is_(True),
                    Task.done_at.is_(None),
                    Task.reminded_at.is_(None),
                    Task.due_at.is_not(None),
                    Task.due_at <= now + timedelta(hours=1),
                )
            )
        )
        for task in due:
            notify(
                db,
                task.studio_id,
                "task_due",
                f"Task due: {task.title}",
                None,
                f"/clients/{task.client_id}" if task.client_id else "/tasks",
            )
            task.reminded_at = now
            count += 1
        await db.commit()
    return count


# --- leads ---------------------------------------------------------------------------------


def _lead_out(lead: Lead) -> LeadOut:
    return LeadOut(
        id=lead.id,
        name=lead.name,
        phone=lead.phone,
        email=lead.email,
        event_date=lead.event_date,
        message=lead.message,
        source=lead.source,
        status=lead.status,
        client_id=lead.client_id,
        created_at=lead.created_at,
    )


async def record_enquiry(
    db: AsyncSession, studio: Studio, data: EnquiryIn, source: str, ref: str | None, ip: str
) -> None:
    if not (data.phone or data.email):
        raise UnprocessableError(
            "Add a mobile number or email so the studio can reply.", code="contact_required"
        )
    await rate_limit.hit(f"enquiry:{studio.id}:{ip}", limit=5, window_seconds=3600)
    db.add(
        Lead(
            studio_id=studio.id,
            name=data.name,
            phone=data.phone,
            email=data.email,
            event_date=data.event_date.isoformat() if data.event_date else None,
            message=data.message,
            source=source,
            source_ref=ref,
        )
    )
    notify(
        db,
        studio.id,
        "new_lead",
        f"New enquiry from {data.name}",
        (data.message or "")[:200],
        "/leads",
    )
    await db.commit()
    if studio.lead_whatsapp_alerts and studio.whatsapp:
        await _whatsapp_lead_alert(studio, data)


def _one_line(text: str, limit: int) -> str:
    """WhatsApp template values can't hold line breaks or long runs of spaces."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


async def _whatsapp_lead_alert(studio: Studio, data: EnquiryIn) -> None:
    """Sends the enquiry to the studio's own WhatsApp (studio setting, on by default)."""
    contact = " / ".join(x for x in (data.phone, data.email) if x)
    details = " ".join(
        x
        for x in (
            f"Event {data.event_date:%d %b %Y}." if data.event_date else "",
            f'"{_one_line(data.message, 300)}"' if data.message else "",
        )
        if x
    )
    await send(
        "whatsapp",
        studio.whatsapp or "",
        "new_lead",
        [
            _one_line(studio.name, 80),
            _one_line(data.name, 80),
            contact,
            details or "No message.",
            f"{get_settings().frontend_url.rstrip('/')}/leads",
        ],
        studio_id=studio.id,
    )


async def list_leads(db: AsyncSession, ctx: StudioContext) -> list[LeadOut]:
    ctx.require(Capability.CLIENTS_READ)
    rows = await db.scalars(
        select(Lead).where(Lead.studio_id == ctx.studio_id).order_by(Lead.created_at.desc()).limit(500)
    )
    return [_lead_out(lead) for lead in rows]


async def update_lead(db: AsyncSession, ctx: StudioContext, lead_id: uuid.UUID, data: LeadUpdate) -> LeadOut:
    ctx.require(Capability.CLIENTS_WRITE)
    lead = await db.scalar(select(Lead).where(Lead.id == lead_id, Lead.studio_id == ctx.studio_id))
    if lead is None:
        raise NotFoundError("Enquiry not found.")
    lead.status = data.status
    await db.commit()
    return _lead_out(lead)


async def convert_lead(db: AsyncSession, ctx: StudioContext, lead_id: uuid.UUID) -> LeadOut:
    """Turns an enquiry into a client record (then book them as usual)."""
    ctx.require(Capability.CLIENTS_WRITE)
    lead = await db.scalar(select(Lead).where(Lead.id == lead_id, Lead.studio_id == ctx.studio_id))
    if lead is None:
        raise NotFoundError("Enquiry not found.")
    if lead.client_id is None:
        client = Client(
            studio_id=ctx.studio_id,
            full_name=lead.name,
            phone=lead.phone,
            email=lead.email,
            notes=lead.message,
        )
        db.add(client)
        await db.flush()
        lead.client_id = client.id
    lead.status = "converted"
    audit.record(
        db,
        "lead.converted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="lead",
        entity_id=lead.id,
    )
    await db.commit()
    return _lead_out(lead)
