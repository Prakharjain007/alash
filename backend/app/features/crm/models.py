import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class Task(UUIDPrimaryKey, Timestamps, Base):
    """A to-do with an optional reminder, linked to a client or booking (PRD C). Priority and
    several assignees per task (O5); no custom statuses, effort or templates."""

    __tablename__ = "tasks"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    # A follow-up on an enquiry (moves to the client when the enquiry becomes one).
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime | None]
    remind: Mapped[bool] = mapped_column(default=True)
    reminded_at: Mapped[datetime | None]
    done_at: Mapped[datetime | None]
    priority: Mapped[str] = mapped_column(String(8), default="normal", server_default="normal")
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (Index("ix_tasks_studio_due", "studio_id", "due_at"),)


class TaskPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    URGENT = "urgent"


class TaskAssignee(Base):
    """A team member a task is assigned to; a task can have several (owner decision O5)."""

    __tablename__ = "task_assignees"

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True)
    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("memberships.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))


class Lead(UUIDPrimaryKey, Base):
    """An enquiry from the Enquire button in a gallery or on the guest page (PRD C)."""

    __tablename__ = "leads"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(254))
    event_date: Mapped[str | None] = mapped_column(String(20))
    message: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20))  # gallery | guest (portfolio on older leads)
    source_ref: Mapped[str | None] = mapped_column(String(60))
    service: Mapped[str | None] = mapped_column(String(120))  # what they asked about (public page)
    slot: Mapped[str | None] = mapped_column(String(80))  # the time slot they chose, e.g. Evening 18:00-23:00
    status: Mapped[str] = mapped_column(String(12), default="new")  # new | contacted | converted | closed
    client_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("clients.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (Index("ix_leads_studio_created", "studio_id", "created_at"),)
