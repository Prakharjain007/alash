import uuid
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.audit.models import AuditLog


def record(
    db: AsyncSession,
    action: str,
    *,
    actor_user_id: uuid.UUID | None,
    studio_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    ip: str | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    """Adds an audit row to the caller's transaction; it commits or rolls back with the change."""
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    db.add(
        AuditLog(
            action=action,
            actor_user_id=actor_user_id,
            studio_id=studio_id,
            entity_type=entity_type,
            entity_id=entity_id,
            ip=ip,
            request_id=request_id,
            data=data or {},
        )
    )
