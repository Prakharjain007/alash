from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from app.database.session import session_factory
from app.features.audit.models import AuditLog
from app.features.auth import service as auth_service
from app.features.auth.models import AuthSession
from tests.conftest import Api
from tests.helpers import register


async def test_purge_removes_expired_sessions(client: Api) -> None:
    await register(client, "purge@example.com")
    async with session_factory()() as db:
        await db.execute(update(AuthSession).values(expires_at=datetime.now(UTC) - timedelta(days=1)))
        await db.commit()
        removed = await auth_service.purge_expired(db)
        await db.commit()
        assert removed["sessions"] == 1
        assert await db.scalar(select(func.count()).select_from(AuthSession)) == 0


async def test_audit_log_records_actions(client: Api) -> None:
    await register(client, "audit@example.com")
    await client.post("/api/v1/studios", json={"name": "Audited"})
    async with session_factory()() as db:
        actions = set(await db.scalars(select(AuditLog.action)))
    assert {"auth.register", "auth.login", "studio.created"} <= actions
