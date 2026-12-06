"""Per-member assistant transcripts."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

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
