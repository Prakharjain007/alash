"""Per-member assistant transcripts."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, UUIDPrimaryKey


class AssistantExchange(UUIDPrimaryKey, Base):
    __tablename__ = "assistant_exchanges"
    __table_args__ = (
        Index("ix_assistant_exchanges_membership_access", "membership_id", "access_updated_at", "id"),
    )

    membership_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("memberships.id", ondelete="CASCADE"))
    access_updated_at: Mapped[datetime]
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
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
