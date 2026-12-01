import uuid
from typing import Any

from sqlalchemy import BigInteger, ForeignKey, SmallInteger, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class StudioPackage(UUIDPrimaryKey, Timestamps, Base):
    """A premade package the studio sells (Silver, Gold...): a price and what it includes. Picking
    it on a booking fills the package and total; the booking's first quotation starts from it."""

    __tablename__ = "studio_packages"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    price_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    description: Mapped[str | None] = mapped_column(String(1000))
    # Lists in the quotation maker's shapes: services [{count, name}] for every function,
    # deliverables and complimentary [{count, name}], add_ons [{name, price_paise, unit, quantity}].
    services: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    deliverables: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    complimentary: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    add_ons: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    position: Mapped[int] = mapped_column(SmallInteger, default=0)
    archived: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    __table_args__ = (UniqueConstraint("studio_id", "name", name="uq_studio_packages_name"),)


class StudioService(UUIDPrimaryKey, Timestamps, Base):
    """One line of the studio's price list: a service (Candid photographer), a deliverable (Album) or
    an add-on (Drone), with what it costs the studio and what the studio usually charges. The cost
    shows only to people who see money, as the margin in the quotation maker; it never prints."""

    __tablename__ = "studio_services"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(12), default="service")  # service | deliverable | add_on
    cost_paise: Mapped[int | None] = mapped_column(BigInteger)
    price_paise: Mapped[int | None] = mapped_column(BigInteger)
    unit: Mapped[str | None] = mapped_column(String(30))  # e.g. "per day", "per sheet"
    archived: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    __table_args__ = (UniqueConstraint("studio_id", "name", name="uq_studio_services_name"),)
