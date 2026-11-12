import uuid
from datetime import date, time
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, SmallInteger, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.studios.models import Membership


class OrderStatus(StrEnum):
    # "Query" in the app: the family is considering a quotation. Its dates are tentative: they
    # show on the calendar and warn, but never block crew (owner request, 2026-11-11).
    QUOTED = "quoted"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    DECLINED = "declined"  # a query the family turned down; kept apart from real cancellations


# Stages that no longer hold dates or crew.
CLOSED_STATUSES = (OrderStatus.CANCELLED, OrderStatus.DECLINED)


class Order(UUIDPrimaryKey, Timestamps, Base):
    """A booking (usually a wedding) with one or more functions."""

    __tablename__ = "orders"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    package_name: Mapped[str | None] = mapped_column(String(120))
    # The couple's own WhatsApp number, for their album selection link. The client (who booked)
    # may be a parent; the 1-2 day-of contacts (POCs) are separate.
    couple_phone: Mapped[str | None] = mapped_column(String(20))
    couple_phone_2: Mapped[str | None] = mapped_column(String(20))  # the other partner's mobile
    package_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("studio_packages.id", ondelete="SET NULL")
    )  # the premade package it was sold as (its name is kept in package_name)
    total_amount_paise: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[OrderStatus] = mapped_column(String(20), default=OrderStatus.CONFIRMED)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Default Drive for this booking's originals (None: the studio's default Drive).
    drive_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("drive_connections.id", ondelete="SET NULL")
    )

    client: Mapped[Client] = relationship(lazy="raise")
    functions: Mapped[list[EventFunction]] = relationship(
        back_populates="order",
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="(EventFunction.event_date, EventFunction.position)",
    )
    contacts: Mapped[list[OrderContact]] = relationship(
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderContact.position",
    )

    __table_args__ = (
        Index("ix_orders_studio_status_created", "studio_id", "status", "created_at"),
        CheckConstraint("total_amount_paise >= 0", name="total_non_negative"),
    )


class EventFunction(UUIDPrimaryKey, Timestamps, Base):
    """One function of a booking (Haldi, Sangeet, Wedding...) on its own date and venue."""

    __tablename__ = "event_functions"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    event_date: Mapped[date | None]  # None: date to be decided
    # The date is pencilled in, not fixed: shown as tentative and its clashes only warn.
    date_tentative: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    start_time: Mapped[time | None]
    end_time: Mapped[time | None]
    venue: Mapped[str | None] = mapped_column(String(300))
    notes: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)

    order: Mapped[Order] = relationship(back_populates="functions", lazy="raise")
    crew_links: Mapped[list[FunctionCrew]] = relationship(
        lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )
    staff_links: Mapped[list[FunctionStaff]] = relationship(
        lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (Index("ix_event_functions_studio_date", "studio_id", "event_date"),)


class FunctionCrew(Base):
    __tablename__ = "function_crew"

    function_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_functions.id", ondelete="CASCADE"), primary_key=True
    )
    crew_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("crew_members.id", ondelete="RESTRICT"), primary_key=True
    )
    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))

    crew_member: Mapped[CrewMember] = relationship(lazy="raise")

    __table_args__ = (Index("ix_function_crew_studio_crew", "studio_id", "crew_member_id"),)


class FunctionStaff(Base):
    """Studio team members (app users) assigned to a function."""

    __tablename__ = "function_staff"

    function_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_functions.id", ondelete="CASCADE"), primary_key=True
    )
    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("memberships.id", ondelete="CASCADE"), primary_key=True
    )
    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))

    membership: Mapped[Membership] = relationship(lazy="raise")

    __table_args__ = (Index("ix_function_staff_membership", "membership_id"),)


class OrderContact(UUIDPrimaryKey, Base):
    """Point-of-contact people for a booking (max 2), e.g. the bride's brother."""

    __tablename__ = "order_contacts"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    relation: Mapped[str | None] = mapped_column(String(60))
    position: Mapped[int] = mapped_column(SmallInteger, default=0)
