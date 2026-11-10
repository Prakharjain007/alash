import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class CrewMember(UUIDPrimaryKey, Timestamps, Base):
    """Freelance crew in the studio's master list. Crew never log in (PRD section D)."""

    __tablename__ = "crew_members"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(60))  # e.g. "Candid photographer", "Drone"
    phone: Mapped[str | None] = mapped_column(String(20))
    daily_rate_paise: Mapped[int | None] = mapped_column(BigInteger)
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))

    __table_args__ = (
        Index("ix_crew_members_studio_name", "studio_id", "name"),
        CheckConstraint("daily_rate_paise IS NULL OR daily_rate_paise >= 0", name="rate_non_negative"),
    )
