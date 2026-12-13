import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class SupportQuestion(UUIDPrimaryKey, Timestamps, Base):
    """A question a studio member asked from Help & FAQ that the FAQ didn't answer. It reaches the
    Studio Slate team (platform admins), who answer it from the admin area; the answer shows back
    in the studio's Help page and as an in-app alert."""

    __tablename__ = "support_questions"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    asked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    topic: Mapped[str] = mapped_column(String(40))
    question: Mapped[str] = mapped_column(Text)
    # The page the person was on, so support can see the context (a path, never a full URL).
    page: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | answered | closed
    answer: Mapped[str | None] = mapped_column(Text)
    answered_at: Mapped[datetime | None]
    answered_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        Index("ix_support_questions_studio_created", "studio_id", "created_at"),
        Index("ix_support_questions_status_created", "status", "created_at"),
    )
