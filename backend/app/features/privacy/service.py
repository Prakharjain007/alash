"""Privacy and data rights (PRD N, DPDP Act): studio data export, studio deletion, account deletion."""

import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, UnprocessableError
from app.core.permissions import Role
from app.database.base import Base
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.privacy import schemas
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus, Studio
from app.integrations.storage import get_storage

# Tables exported per studio (business records; no secrets, tokens or biometric vectors).
EXPORT_TABLES = [
    "clients",
    "orders",
    "event_functions",
    "order_contacts",
    "crew_members",
    "business_profiles",
    "invoices",
    "invoice_lines",
    "payments",
    "expenses",
    "quotations",
    "galleries",
    "gallery_selectors",
    "photo_folders",
    "photos",
    "tasks",
    "leads",
    "audit_logs",
]
_SKIP_COLUMNS = {
    "token",
    "token_hash",
    "pin_hash",
    "refresh_token_encrypted",
    "billing_passcode_hash",
    "embedding",
}


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, bytes):
        return None
    return str(value) if not isinstance(value, (int, float, bool, str, dict, list, type(None))) else value


async def export_studio(db: AsyncSession, studio: StudioContext) -> bytes:
    """A ZIP of the studio's business records as JSON files (owner only)."""
    if studio.role != Role.OWNER:
        raise ForbiddenError("Only the studio owner can export all studio data.")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in EXPORT_TABLES:
            table = Base.metadata.tables[name]
            column = table.c.get("studio_id")
            query = select(table)
            if column is not None:
                query = query.where(column == studio.studio_id)
            elif name == "invoice_lines":
                invoices = Base.metadata.tables["invoices"]
                query = query.where(
                    table.c.invoice_id.in_(
                        select(invoices.c.id).where(invoices.c.studio_id == studio.studio_id)
                    )
                )
            elif name == "gallery_selectors":
                galleries = Base.metadata.tables["galleries"]
                query = query.where(
                    table.c.gallery_id.in_(
                        select(galleries.c.id).where(galleries.c.studio_id == studio.studio_id)
                    )
                )
            else:
                continue
            rows = [
                {k: _plain(v) for k, v in row._mapping.items() if k not in _SKIP_COLUMNS}
                for row in await db.execute(query)
            ]
            archive.writestr(f"{name}.json", json.dumps(rows, indent=1, ensure_ascii=False))
        archive.writestr(
            "README.txt",
            "Your studio data, exported "
            f"{datetime.now(UTC).isoformat()}. Original photos are in your Google Drive.\n",
        )
    audit.record(db, "privacy.exported", actor_user_id=studio.user.id, studio_id=studio.studio_id)
    await db.commit()
    return buffer.getvalue()


async def delete_studio(db: AsyncSession, studio: StudioContext, body: schemas.DeleteStudioIn) -> None:
    """Deletes the studio and everything in it from our systems. Drive originals are untouched."""
    if studio.role != Role.OWNER:
        raise ForbiddenError("Only the studio owner can delete the studio.")
    if body.confirm_name != studio.studio.name:
        raise UnprocessableError("Type the studio name exactly to confirm.", code="confirm_mismatch")
    studio_id = studio.studio_id
    await get_storage().delete_prefix(f"studios/{studio_id}/")
    await db.execute(delete(Studio).where(Studio.id == studio_id))
    audit.record(db, "privacy.studio_deleted", actor_user_id=studio.user.id, data={"studio": str(studio_id)})
    await db.commit()


async def delete_account(db: AsyncSession, user: User) -> None:
    owned = await db.scalar(
        select(func.count())
        .select_from(Membership)
        .where(
            Membership.user_id == user.id,
            Membership.role == Role.OWNER,
            Membership.status == MembershipStatus.ACTIVE,
        )
    )
    if owned:
        raise ConflictError(
            "Delete or hand over your studio before deleting your account.", code="owns_studio"
        )
    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()
