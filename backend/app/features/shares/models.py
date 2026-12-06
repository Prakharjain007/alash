import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class Share(UUIDPrimaryKey, Timestamps, Base):
    """A view-and-download link for photos the studio ticked on its own disk and uploaded.

    Separate from a booking's album and selection: its photos carry `share_id` (never `order_id`),
    so galleries, picks, faces and exports never see them. `order_id` only says which booking the
    share was made from (none for a standalone share). The browser makes the web-size copies (kept
    here, in R2) and sends each original straight to the studio's Google Drive
    (`<root>/Shares/<title>/`): an original never passes through our storage. On expiry the web
    copies are deleted; the originals stay in Drive and the share stays as a record.
    """

    __tablename__ = "shares"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    message: Mapped[str | None] = mapped_column(String(500))
    code: Mapped[str] = mapped_column(String(24), unique=True)
    pin_hash: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime]
    # Set once expiry deleted the web copies; the link then says the share has ended.
    purged_at: Mapped[datetime | None]
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
