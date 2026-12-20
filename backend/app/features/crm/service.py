"""CRM: tasks with reminders, and leads from Enquire buttons (galleries, guest app)."""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.database.session import session_factory
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.auth.schemas import Phone
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.crm.models import Lead, Task, TaskAssignee, TaskPriority
from app.features.notifications.service import notify, send
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus, Studio


def _now() -> datetime:
    return datetime.now(UTC)


class TaskIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    notes: Annotated[str, StringConstraints(max_length=5000)] | None = None
    due_at: datetime | None = None
    remind: bool = True
    client_id: uuid.UUID | None = None
    order_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = Field(default=None, description="A follow-up on this enquiry")
    priority: TaskPriority = TaskPriority.NORMAL
    assignee_membership_ids: list[uuid.UUID] = Field(
        default_factory=list, max_length=20, description="Team members the task is for (several allowed)"
    )
    done: bool = False


class TaskAssigneeOut(BaseModel):
    membership_id: uuid.UUID
    name: str


class TaskOut(BaseModel):
    id: uuid.UUID
    title: str
    notes: str | None
    due_at: datetime | None
    remind: bool
    done: bool
    priority: TaskPriority
    client_id: uuid.UUID | None
    client_name: str | None
    order_id: uuid.UUID | None
    order_title: str | None
    lead_id: uuid.UUID | None = None
    lead_name: str | None = None
    assignees: list[TaskAssigneeOut]
    overdue: bool


class EnquiryIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    phone: Phone | None = None
    email: EmailStr | None = None
    event_date: date | None = Field(default=None, description="The event the visitor is asking about")
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None


class ManualEnquiryIn(EnquiryIn):
    channel: Literal["phone", "whatsapp", "instagram", "referral", "walk_in", "other"]


class LeadOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    event_date: str | None
    message: str | None
    source: str
    source_ref: str | None = Field(default=None, description="Channel for public-page enquiries")
    next_follow_up: datetime | None = Field(default=None, description="The earliest open follow-up")
    service: str | None = None
    slot: str | None = None
    status: str
    client_id: uuid.UUID | None
    created_at: datetime


class LeadUpdate(BaseModel):
    status: Literal["new", "contacted", "converted", "closed"]


# --- tasks ---------------------------------------------------------------------------------


async def _assignees(db: AsyncSession, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[TaskAssigneeOut]]:
    out: dict[uuid.UUID, list[TaskAssigneeOut]] = defaultdict(list)
    if not task_ids:
        return out
    rows = await db.execute(
        select(TaskAssignee.task_id, TaskAssignee.membership_id, User.full_name, User.email, User.phone)
        .join(Membership, Membership.id == TaskAssignee.membership_id)
        .join(User, User.id == Membership.user_id)
        .where(TaskAssignee.task_id.in_(task_ids))
        .order_by(User.full_name)
    )
    for task_id, membership_id, name, email, phone in rows:
        out[task_id].append(
            TaskAssigneeOut(membership_id=membership_id, name=name or email or phone or "Team member")
        )
    return out


async def _task_outs(db: AsyncSession, tasks: list[Task]) -> list[TaskOut]:
    client_ids = {t.client_id for t in tasks if t.client_id}
    order_ids = {t.order_id for t in tasks if t.order_id}
    lead_ids = {t.lead_id for t in tasks if t.lead_id}
    leads: dict[uuid.UUID, str] = (
        {i: n for i, n in await db.execute(select(Lead.id, Lead.name).where(Lead.id.in_(lead_ids)))}
        if lead_ids
        else {}
    )
    clients: dict[uuid.UUID, str] = {}
    orders: dict[uuid.UUID, str] = {}
    if client_ids:
        clients = {
            cid: name
            for cid, name in await db.execute(
                select(Client.id, Client.full_name).where(Client.id.in_(client_ids))
            )
        }
    if order_ids:
        orders = {
            oid: title
            for oid, title in await db.execute(select(Order.id, Order.title).where(Order.id.in_(order_ids)))
        }
    assignees = await _assignees(db, [t.id for t in tasks])
    now = _now()
    return [
        TaskOut(
            id=t.id,
            title=t.title,
            notes=t.notes,
            due_at=t.due_at,
            remind=t.remind,
            done=t.done_at is not None,
            priority=TaskPriority(t.priority),
            client_id=t.client_id,
            client_name=clients.get(t.client_id) if t.client_id else None,
            order_id=t.order_id,
            order_title=orders.get(t.order_id) if t.order_id else None,
            lead_id=t.lead_id,
            lead_name=leads.get(t.lead_id) if t.lead_id else None,
            assignees=assignees.get(t.id, []),
            overdue=bool(t.due_at and t.done_at is None and t.due_at < now),
        )
        for t in tasks
    ]


async def _validate(db: AsyncSession, ctx: StudioContext, data: TaskIn) -> list[uuid.UUID]:
    """Checks the links belong to this studio; returns the assignees without repeats."""
    if data.client_id and not await db.scalar(
        select(Client.id).where(Client.id == data.client_id, Client.studio_id == ctx.studio_id)
    ):
        raise UnprocessableError("Client not found.", code="invalid_client")
    if data.order_id and not await db.scalar(
        select(Order.id).where(Order.id == data.order_id, Order.studio_id == ctx.studio_id)
    ):
        raise UnprocessableError("Booking not found.", code="invalid_order")
    if data.lead_id and not await db.scalar(
        select(Lead.id).where(Lead.id == data.lead_id, Lead.studio_id == ctx.studio_id)
    ):
        raise UnprocessableError("Enquiry not found.", code="invalid_lead")
    wanted = list(dict.fromkeys(data.assignee_membership_ids))
    if wanted:
        found = set(
            await db.scalars(
                select(Membership.id).where(Membership.id.in_(wanted), Membership.studio_id == ctx.studio_id)
            )
        )
        if len(found) != len(wanted):
            raise UnprocessableError("Team member not found.", code="invalid_staff")
    return wanted


async def list_tasks(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    client_id: uuid.UUID | None,
    order_id: uuid.UUID | None,
    include_done: bool,
    lead_id: uuid.UUID | None = None,
) -> list[TaskOut]:
    ctx.require(Capability.CLIENTS_READ)
    query = select(Task).where(Task.studio_id == ctx.studio_id)
    if client_id:
        query = query.where(Task.client_id == client_id)
    if order_id:
        query = query.where(Task.order_id == order_id)
    if lead_id:
        query = query.where(Task.lead_id == lead_id)
    if not include_done:
        query = query.where(Task.done_at.is_(None))
    rows = await db.scalars(
        query.order_by(Task.done_at.is_not(None), Task.due_at.asc().nulls_last()).limit(500)
    )
    return await _task_outs(db, list(rows))


async def save_task(
    db: AsyncSession, ctx: StudioContext, data: TaskIn, task_id: uuid.UUID | None = None
) -> TaskOut:
    ctx.require(Capability.CLIENTS_WRITE)
    if data.lead_id is not None:
        from app.features.subscriptions import entitlements

        await entitlements.require(db, ctx.studio_id, entitlements.Feature.ENQUIRY_FOLLOWUPS)
    assignee_ids = await _validate(db, ctx, data)
    task: Task | None
    if task_id is None:
        task = Task(studio_id=ctx.studio_id, created_by=ctx.user.id)
        db.add(task)
    else:
        task = await db.scalar(select(Task).where(Task.id == task_id, Task.studio_id == ctx.studio_id))
        if task is None:
            raise NotFoundError("Task not found.")
    for field in ("title", "notes", "due_at", "remind", "client_id", "order_id", "lead_id"):
        new = getattr(data, field)
        if field == "due_at" and new != task.due_at:
            task.reminded_at = None
        setattr(task, field, new)
    task.priority = data.priority.value
    task.done_at = (task.done_at or _now()) if data.done else None
    await db.flush()
    current = set(await db.scalars(select(TaskAssignee.membership_id).where(TaskAssignee.task_id == task.id)))
    if current != set(assignee_ids):
        await db.execute(delete(TaskAssignee).where(TaskAssignee.task_id == task.id))
        db.add_all(
            TaskAssignee(task_id=task.id, membership_id=m, studio_id=ctx.studio_id) for m in assignee_ids
        )
    await db.commit()
    await db.refresh(task)
    return (await _task_outs(db, [task]))[0]


async def delete_task(db: AsyncSession, ctx: StudioContext, task_id: uuid.UUID) -> None:
    ctx.require(Capability.CLIENTS_WRITE)
    task = await db.scalar(select(Task).where(Task.id == task_id, Task.studio_id == ctx.studio_id))
    if task is None:
        raise NotFoundError("Task not found.")
    await db.delete(task)
    await db.commit()


async def task_reminders(now: datetime | None = None) -> int:
    """Reminder when a task falls due within the next hour: one in-app alert that names who the
    task is for, plus an email to each active assignee who has an email address."""
    now = now or _now()
    count = 0
    frontend = get_settings().frontend_url.rstrip("/")
    emails: list[tuple[uuid.UUID, str, list[str]]] = []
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
        people: dict[uuid.UUID, list[tuple[str, str | None]]] = defaultdict(list)
        if due:
            for task_id, name, email in await db.execute(
                select(TaskAssignee.task_id, User.full_name, User.email)
                .join(Membership, Membership.id == TaskAssignee.membership_id)
                .join(User, User.id == Membership.user_id)
                .where(
                    TaskAssignee.task_id.in_([t.id for t in due]),
                    Membership.status == MembershipStatus.ACTIVE,
                )
                .order_by(User.full_name)
            ):
                people[task_id].append((name or email or "Team member", email))
        for task in due:
            link = f"/clients/{task.client_id}" if task.client_id else "/tasks"
            names = [name for name, _ in people[task.id]]
            notify(
                db,
                task.studio_id,
                "task_due",
                f"Task due: {task.title}",
                f"For {', '.join(names)}" if names else None,
                link,
            )
            for name, email in people[task.id]:
                if email:
                    emails.append((task.studio_id, email, [name, task.title, f"{frontend}{link}"]))
            task.reminded_at = now
            count += 1
        await db.commit()
    for studio_id, email, params in emails:
        await send(
            "email", email, "task_due", params, studio_id=studio_id, subject=f"Task due: {params[1]}"[:150]
        )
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
        source_ref=lead.source_ref if lead.source in ("profile", "manual") else None,
        service=lead.service,
        slot=lead.slot,
        status=lead.status,
        client_id=lead.client_id,
        created_at=lead.created_at,
    )


async def create_manual_lead(db: AsyncSession, ctx: StudioContext, data: ManualEnquiryIn) -> LeadOut:
    ctx.require(Capability.CLIENTS_WRITE)
    if not (data.phone or data.email):
        raise UnprocessableError("Add a mobile number or email.", code="contact_required")
    lead = Lead(
        studio_id=ctx.studio_id,
        name=data.name,
        phone=data.phone,
        email=data.email,
        event_date=data.event_date.isoformat() if data.event_date else None,
        message=data.message,
        source="manual",
        source_ref=data.channel,
    )
    db.add(lead)
    await db.commit()
    await db.refresh(lead)
    return _lead_out(lead)


async def create_assistant_lead(db: AsyncSession, ctx: StudioContext, data: EnquiryIn) -> LeadOut:
    ctx.require(Capability.CLIENTS_WRITE)
    filters = []
    if data.phone:
        filters.append(Client.phone == data.phone)
    if data.email:
        filters.append(func.lower(Client.email) == data.email.lower())
    matches = (
        (
            await db.scalars(
                select(Client.id).where(Client.studio_id == ctx.studio_id, or_(*filters)).limit(2)
            )
        ).all()
        if filters
        else []
    )
    if len(matches) > 1:
        raise UnprocessableError(
            "More than one client matches these contact details. Review them in Clients."
        )
    lead = Lead(
        studio_id=ctx.studio_id,
        name=data.name,
        phone=data.phone,
        email=data.email,
        event_date=data.event_date.isoformat() if data.event_date else None,
        message=data.message,
        source="assistant",
        client_id=matches[0] if matches else None,
    )
    db.add(lead)
    await db.commit()
    await db.refresh(lead)
    return _lead_out(lead)


async def record_enquiry(
    db: AsyncSession,
    studio: Studio,
    data: EnquiryIn,
    source: str,
    ref: str | None,
    ip: str,
    service: str | None = None,
    slot: str | None = None,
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
            service=service,
            slot=slot,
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
    rows = list(
        await db.scalars(
            select(Lead).where(Lead.studio_id == ctx.studio_id).order_by(Lead.created_at.desc()).limit(500)
        )
    )
    nexts = {
        lid: due
        for lid, due in await db.execute(
            select(Task.lead_id, func.min(Task.due_at))
            .where(
                Task.studio_id == ctx.studio_id,
                Task.lead_id.in_([lead.id for lead in rows]),
                Task.done_at.is_(None),
            )
            .group_by(Task.lead_id)
        )
    }
    out = []
    for lead in rows:
        item = _lead_out(lead)
        item.next_follow_up = nexts.get(lead.id)
        out.append(item)
    return out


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
    # Follow-ups on the enquiry now show on the client too.
    for task in await db.scalars(select(Task).where(Task.lead_id == lead.id, Task.client_id.is_(None))):
        task.client_id = lead.client_id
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
