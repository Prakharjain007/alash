"""Clears a platform admin's authenticator app (lost or replaced phone), so they set up a new one
at their next visit to the admin area. Their sessions are signed out too.

    uv run python scripts/reset_admin_mfa.py admin@example.com
"""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.database.session import dispose_engine, init_engine, session_factory
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.auth.service import revoke_all_sessions


async def main(email: str) -> int:
    init_engine(get_settings())
    try:
        async with session_factory()() as db:
            user = await db.scalar(select(User).where(User.email == email.strip().lower()))
            if user is None or not user.is_superadmin:
                print("No platform admin with that email.")
                return 1
            user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
            await revoke_all_sessions(db, user.id)
            audit.record(db, "auth.mfa_reset", actor_user_id=None, data={"user_id": str(user.id)})
            await db.commit()
            print("Authenticator app cleared; they will set up a new one at next sign-in.")
            return 0
    finally:
        await dispose_engine()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
