import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class Client(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "clients"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(254))
    city: Mapped[str | None] = mapped_column(String(80))
    address: Mapped[str | None] = mapped_column(String(300))
    notes: Mapped[str | None] = mapped_column(Text)
    # Where the client came from (Instagram, Referral, ... or the studio's own words).
    source: Mapped[str | None] = mapped_column(String(40))
    company: Mapped[str | None] = mapped_column(String(120))
    gstin: Mapped[str | None] = mapped_column(String(20))  # validated as a GSTIN for Indian studios
    # Other family members the studio deals with: [{name, phone, relation}], at most 4.
    contacts: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    # Set by the studio when the client went elsewhere; the rest of the status is computed.
    lost_at: Mapped[datetime | None]
    lost_reason: Mapped[str | None] = mapped_column(String(200))

    __table_args__ = (
        Index("ix_clients_studio_name", "studio_id", "full_name"),
        Index("ix_clients_studio_phone", "studio_id", "phone"),
    )
