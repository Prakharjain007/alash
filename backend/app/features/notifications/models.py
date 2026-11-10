import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, UUIDPrimaryKey


class Notification(UUIDPrimaryKey, Base):
    """An in-app alert for a studio (selection submitted, Drive needs reconnecting, new lead...)."""

    __tablename__ = "notifications"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str | None] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(300))
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (Index("ix_notifications_studio_created", "studio_id", "created_at"),)


class MessageLog(UUIDPrimaryKey, Base):
    """Every outbound WhatsApp, SMS and email (no secrets stored), for support and analytics."""

    __tablename__ = "message_logs"

    studio_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    channel: Mapped[str] = mapped_column(String(10))
    to_masked: Mapped[str] = mapped_column(String(40))
    template: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(10))  # sent | failed
    error: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (Index("ix_message_logs_studio_created", "studio_id", "created_at"),)
