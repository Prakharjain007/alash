"""Per-member assistant transcripts."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class AssistantThread(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "assistant_threads"
    __table_args__ = (Index("ix_assistant_threads_member_revision", "membership_id", "access_updated_at"),)

    membership_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("memberships.id", ondelete="CASCADE"))
    access_updated_at: Mapped[datetime]
    title: Mapped[str] = mapped_column(String(100))
    pinned: Mapped[bool] = mapped_column(default=False)
    archived: Mapped[bool] = mapped_column(default=False)


class AssistantPreference(Base):
    __tablename__ = "assistant_preferences"

    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("memberships.id", ondelete="CASCADE"), primary_key=True
    )
    reply_language: Mapped[str] = mapped_column(String(12))
    speech_language: Mapped[str] = mapped_column(String(12))
    studio_check_in: Mapped[bool]


class AssistantExchange(UUIDPrimaryKey, Base):
    __tablename__ = "assistant_exchanges"
    __table_args__ = (
        Index("ix_assistant_exchanges_membership_access", "membership_id", "access_updated_at", "id"),
        Index(
            "ix_assistant_exchanges_member_request",
            "membership_id",
            "request_id",
            unique=True,
            postgresql_where=text("request_id IS NOT NULL"),
        ),
    )

    membership_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("memberships.id", ondelete="CASCADE"))
    access_updated_at: Mapped[datetime]
    thread_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assistant_threads.id", ondelete="CASCADE"), index=True
    )
    request_id: Mapped[uuid.UUID | None]
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    feedback: Mapped[str | None] = mapped_column(String(12))
    links: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB)
    route: Mapped[str | None] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class AssistantAction(Base):
    __tablename__ = "assistant_actions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    exchange_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assistant_exchanges.id", ondelete="CASCADE"), index=True
    )
    summary: Mapped[str] = mapped_column(Text)
    review: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime]
    terminal: Mapped[str | None] = mapped_column(Text)
    exchange: Mapped[AssistantExchange] = relationship()
