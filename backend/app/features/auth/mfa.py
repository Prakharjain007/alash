"""Authenticator-app (TOTP) second step for the platform admin area.

A platform admin sets it up once (scan a QR code, confirm a code), then enters a fresh code to
open the admin area in each session; the step lasts MFA_VALID_FOR, then is asked again. Codes
work once (replay is refused) and wrong codes are rate limited per user. Everyone else never
sees these routes: they answer "not found", like the admin area itself.

Lost the phone? `uv run python scripts/reset_admin_mfa.py <email>` on the server clears it, so
the admin sets it up again at next visit.
"""

import io
from datetime import UTC, datetime, timedelta
from typing import Annotated

import segno
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto, rate_limit, totp
from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from app.features.audit import service as audit
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.auth.service import SessionContext

MFA_VALID_FOR = timedelta(hours=12)

Code = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{3} ?\d{3}$")]


def _now() -> datetime:
    return datetime.now(UTC)


def mfa_passed(ctx: SessionContext) -> bool:
    return bool(
        ctx.user.totp_enabled_at and ctx.session.mfa_at and ctx.session.mfa_at > _now() - MFA_VALID_FOR
    )


async def _admin_only(ctx: CurrentSession) -> SessionContext:
    if not ctx.user.is_superadmin:
        raise NotFoundError()
    return ctx


AdminSession = Annotated[SessionContext, Depends(_admin_only)]
router = APIRouter(prefix="/auth/mfa", tags=["auth"], dependencies=[Depends(_admin_only)])


class MfaStatus(BaseModel):
    enabled: bool  # an authenticator app is set up
    passed: bool  # this session has entered a code recently


class MfaSetup(BaseModel):
    secret: str  # to type into the app by hand
    otpauth_uri: str
    qr_svg: str  # the same link as a QR code (SVG markup)


class CodeIn(BaseModel):
    code: Code


@router.get("", response_model=MfaStatus)
async def mfa_status(ctx: AdminSession) -> MfaStatus:
    return MfaStatus(enabled=ctx.user.totp_enabled_at is not None, passed=mfa_passed(ctx))


@router.post("/setup", response_model=MfaSetup)
async def setup(ctx: AdminSession, db: DbSession) -> MfaSetup:
    """Starts (or restarts) setting up an authenticator app. Not allowed once one is set up."""
    user = ctx.user
    if user.totp_enabled_at is not None:
        raise ConflictError("An authenticator app is already set up.", code="mfa_enabled")
    secret = totp.new_secret()
    user.totp_secret = crypto.encrypt(secret)
    await db.commit()
    uri = totp.provisioning_uri(
        secret, user.email or user.phone or str(user.id), f"{get_settings().product_name} admin"
    )
    buffer = io.BytesIO()
    segno.make(uri, error="m").save(buffer, kind="svg", scale=5, border=2, xmldecl=False)
    return MfaSetup(secret=secret, otpauth_uri=uri, qr_svg=buffer.getvalue().decode())


async def _check(db: AsyncSession, ctx: SessionContext, code: str) -> None:
    user = ctx.user
    await rate_limit.hit(f"mfa:user:{user.id}", limit=5, window_seconds=900)
    secret = crypto.decrypt(user.totp_secret) if user.totp_secret else None
    if secret is None:
        raise ConflictError("Set up your authenticator app first.", code="mfa_not_set_up")
    step = totp.verify(secret, code, after_step=user.totp_last_step)
    if step is None:
        raise UnauthorizedError(
            "That code isn't right. Use the newest code in your app.", code="wrong_mfa_code"
        )
    user.totp_last_step = step
    ctx.session.mfa_at = _now()


@router.post("/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm(body: CodeIn, ctx: AdminSession, db: DbSession) -> None:
    """Finishes setup with the first code from the app."""
    if ctx.user.totp_enabled_at is not None:
        raise ConflictError("An authenticator app is already set up.", code="mfa_enabled")
    await _check(db, ctx, body.code)
    ctx.user.totp_enabled_at = _now()
    audit.record(db, "auth.mfa_enabled", actor_user_id=ctx.user.id)
    await db.commit()


@router.post("/verify", status_code=status.HTTP_204_NO_CONTENT)
async def verify(body: CodeIn, ctx: AdminSession, db: DbSession) -> None:
    """Opens the admin area for this session."""
    if ctx.user.totp_enabled_at is None:
        raise ConflictError("Set up your authenticator app first.", code="mfa_not_set_up")
    await _check(db, ctx, body.code)
    await db.commit()


def require_mfa(ctx: SessionContext) -> None:
    """For admin routes: the session must have passed the authenticator step recently."""
    if not mfa_passed(ctx):
        raise ForbiddenError(
            "Enter the code from your authenticator app to open the admin area.", code="mfa_required"
        )
