"""Sign-up, sign-in (password, phone OTP, Google), sessions, email verification, password reset."""

import asyncio
import hmac
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    UnauthorizedError,
    UnprocessableError,
)
from app.core.permissions import Role, capabilities_for
from app.core.region import region_of
from app.features.audit import service as audit
from app.features.auth import schemas
from app.features.auth.models import AuthSession, AuthToken, OtpCode, PendingSignup, TokenPurpose, User
from app.features.studios.models import Membership, MembershipStatus, Studio
from app.integrations import google
from app.integrations.messaging import get_email_sender, get_sms_sender

log = structlog.get_logger(__name__)

TOKEN_TTL = timedelta(minutes=30)
OTP_TTL = timedelta(minutes=10)
OTP_MAX_ATTEMPTS = 5
SESSION_TOUCH_INTERVAL = timedelta(hours=1)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class ClientInfo:
    ip: str | None
    user_agent: str | None


@dataclass
class SessionContext:
    session: AuthSession
    user: User


# --- sessions -------------------------------------------------------------------------


async def _default_studio_id(db: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    return await db.scalar(
        select(Membership.studio_id)
        .where(Membership.user_id == user_id, Membership.status == MembershipStatus.ACTIVE)
        .order_by(Membership.created_at.desc())
        .limit(1)
    )


async def create_session(db: AsyncSession, user: User, client: ClientInfo) -> str:
    """Creates a session and returns the raw token (only its hash is stored). Caller commits."""
    settings = get_settings()
    token = security.new_token()
    now = _now()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=security.hash_token(token),
            active_studio_id=await _default_studio_id(db, user.id),
            expires_at=now + timedelta(days=settings.session_max_age_days),
            ip=client.ip,
            user_agent=(client.user_agent or "")[:300] or None,
        )
    )
    user.last_login_at = now
    audit.record(db, "auth.login", actor_user_id=user.id, ip=client.ip)
    return token


async def resolve_session(db: AsyncSession, token: str) -> SessionContext | None:
    return await _resolve_session(db, AuthSession.token_hash == security.hash_token(token))


async def resolve_session_id(db: AsyncSession, session_id: uuid.UUID) -> SessionContext | None:
    """Resolve a session already authenticated by a signed, purpose-specific grant."""
    return await _resolve_session(db, AuthSession.id == session_id)


async def _resolve_session(db: AsyncSession, match: ColumnElement[bool]) -> SessionContext | None:
    settings = get_settings()
    now = _now()
    row = (
        await db.execute(
            select(AuthSession, User)
            .join(User, User.id == AuthSession.user_id)
            .where(
                match,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
                User.is_active.is_(True),
            )
        )
    ).one_or_none()
    if row is None:
        return None
    session, user = row
    if session.last_seen_at < now - timedelta(days=settings.session_idle_days):
        session.revoked_at = now
        await db.commit()
        return None
    if session.last_seen_at < now - SESSION_TOUCH_INTERVAL:
        session.last_seen_at = now
        await db.commit()
    return SessionContext(session=session, user=user)


async def revoke_session(db: AsyncSession, session: AuthSession) -> None:
    session.revoked_at = _now()
    audit.record(db, "auth.logout", actor_user_id=session.user_id)
    await db.commit()


async def revoke_all_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


# --- email + password -----------------------------------------------------------------


async def _issue_token(db: AsyncSession, user_id: uuid.UUID, purpose: TokenPurpose) -> str:
    # One live token per purpose: issuing a new one retires the old.
    await db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user_id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None))
        .values(used_at=_now())
    )
    token = security.new_token()
    db.add(
        AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=security.hash_token(token),
            expires_at=_now() + TOKEN_TTL,
        )
    )
    return token


async def _send_verification_email(email: str, token: str) -> None:
    link = f"{get_settings().frontend_url}/verify-email?token={token}"
    await get_email_sender().send(
        to=email,
        subject=f"Confirm your email for {get_settings().product_name}",
        text=f"Confirm your email address by opening this link (valid for 30 minutes):\n\n{link}\n",
    )


SIGNUP_TTL = timedelta(hours=24)


async def register_with_password(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
    studio_name: str | None = None,
    country: str | None = None,
    next_path: str | None = None,
) -> None:
    """Emails a link that finishes signing up. The answer is the same whether or not the email
    already has an account (that address gets a "you already have an account" email instead),
    so sign-up can't be used to find out who is registered."""
    await rate_limit.hit(f"register:email:{email}", limit=5, window_seconds=3600)
    password_hash = security.hash_password(password)  # hashed either way: same timing
    settings = get_settings()
    if await db.scalar(select(User.id).where(User.email == email)):
        await get_email_sender().send(
            to=email,
            subject=f"You already have a {settings.product_name} account",
            text=(
                "Someone tried to create an account with this email, but you already have one.\n\n"
                f"Sign in: {settings.frontend_url}/login\n"
                f"Forgot your password? {settings.frontend_url}/forgot-password\n\n"
                "If it wasn't you, you can ignore this email."
            ),
        )
        return
    # A newer sign-up for the same email replaces any earlier unused link.
    await db.execute(
        update(PendingSignup)
        .where(PendingSignup.email == email, PendingSignup.used_at.is_(None))
        .values(used_at=_now())
    )
    token = security.new_token()
    db.add(
        PendingSignup(
            email=email,
            password_hash=password_hash,
            full_name=full_name,
            studio_name=studio_name,
            country=country,
            next_path=next_path,
            token_hash=security.hash_token(token),
            expires_at=_now() + SIGNUP_TTL,
        )
    )
    await db.commit()
    link = f"{settings.frontend_url}/verify-email?signup={token}"
    await get_email_sender().send(
        to=email,
        subject=f"Finish creating your {settings.product_name} account",
        text=(
            f"Open this link within 24 hours to finish creating your account:\n\n{link}\n\n"
            "If you didn't sign up, ignore this email and no account is made."
        ),
    )


async def confirm_signup(
    db: AsyncSession, *, token: str, client: ClientInfo
) -> tuple[User, str, PendingSignup]:
    """Creates the account from an emailed sign-up link (which proves the inbox) and signs in."""
    pending = await db.scalar(
        select(PendingSignup)
        .where(
            PendingSignup.token_hash == security.hash_token(token),
            PendingSignup.used_at.is_(None),
            PendingSignup.expires_at > _now(),
        )
        .with_for_update()
    )
    if pending is None:
        raise UnprocessableError(
            "This link is invalid or has expired. Sign up again to get a new one.", code="invalid_token"
        )
    pending.used_at = _now()
    if await db.scalar(select(User.id).where(User.email == pending.email)):
        await db.commit()
        raise ConflictError("This email already has an account. Sign in instead.", code="email_taken")
    user = User(
        email=pending.email,
        email_verified_at=_now(),
        password_hash=pending.password_hash,
        full_name=pending.full_name,
    )
    db.add(user)
    await db.flush()
    session_token = await create_session(db, user, client)
    audit.record(db, "auth.register", actor_user_id=user.id, ip=client.ip, data={"method": "password"})
    await db.commit()
    return user, session_token, pending


async def login_with_password(
    db: AsyncSession, *, email: str, password: str, client: ClientInfo
) -> tuple[User, str]:
    await rate_limit.hit(f"login:email:{email}", limit=10, window_seconds=900)
    user = await db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if not security.verify_password(user.password_hash if user else None, password) or user is None:
        raise UnauthorizedError("Incorrect email or password.", code="invalid_credentials")
    if user.password_hash and security.password_needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)
    token = await create_session(db, user, client)
    await db.commit()
    return user, token


async def request_password_reset(db: AsyncSession, *, email: str) -> None:
    """Always succeeds from the caller's point of view (no account enumeration)."""
    await rate_limit.hit(f"reset:email:{email}", limit=3, window_seconds=3600)
    user = await db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user is None:
        return
    token = await _issue_token(db, user.id, TokenPurpose.PASSWORD_RESET)
    audit.record(db, "auth.password_reset_requested", actor_user_id=user.id)
    await db.commit()
    link = f"{get_settings().frontend_url}/reset-password?token={token}"
    await get_email_sender().send(
        to=email,
        subject=f"Reset your {get_settings().product_name} password",
        text=(
            "Someone asked to reset the password for this account. If it was you, open this "
            f"link within 30 minutes:\n\n{link}\n\nIf it wasn't you, ignore this email."
        ),
    )


async def _consume_token(db: AsyncSession, token: str, purpose: TokenPurpose) -> AuthToken:
    row = await db.scalar(
        select(AuthToken)
        .where(
            AuthToken.token_hash == security.hash_token(token),
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > _now(),
        )
        .with_for_update()
    )
    if row is None:
        raise UnprocessableError("This link is invalid or has expired.", code="invalid_token")
    row.used_at = _now()
    return row


async def reset_password(db: AsyncSession, *, token: str, password: str) -> None:
    row = await _consume_token(db, token, TokenPurpose.PASSWORD_RESET)
    user = await db.get_one(User, row.user_id)
    user.password_hash = security.hash_password(password)
    if user.email_verified_at is None:  # the reset link proves control of the inbox
        user.email_verified_at = _now()
    await revoke_all_sessions(db, user.id)
    audit.record(db, "auth.password_reset", actor_user_id=user.id)
    await db.commit()


async def verify_email(db: AsyncSession, *, token: str) -> None:
    row = await _consume_token(db, token, TokenPurpose.EMAIL_VERIFY)
    user = await db.get_one(User, row.user_id)
    user.email_verified_at = _now()
    audit.record(db, "auth.email_verified", actor_user_id=user.id)
    await db.commit()


async def resend_verification(db: AsyncSession, user: User) -> None:
    if user.email is None or user.email_verified_at is not None:
        raise ConflictError("Your email is already verified.", code="already_verified")
    await rate_limit.hit(f"verify:user:{user.id}", limit=3, window_seconds=3600)
    token = await _issue_token(db, user.id, TokenPurpose.EMAIL_VERIFY)
    await db.commit()
    await _send_verification_email(user.email, token)


# --- phone OTP --------------------------------------------------------------------------


def _secret_input(value: str) -> str:
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.digest(key, value.encode(), "sha256").hex()


def _otp_hash(phone: str, code: str, scope: str) -> str:
    if scope == "login":
        return security.hash_token(f"{phone}:{code}")
    return _secret_input(f"otp:{scope}:{phone}:{code}")


async def request_otp(db: AsyncSession, *, phone: str, scope: str = "login") -> datetime:
    if not phone.startswith("+91"):
        # Codes go out by SMS through MSG91 (India). US pilot studios sign in with email or Google.
        raise UnprocessableError(
            "Phone sign-in works with Indian mobile numbers. Use email or Google instead.",
            code="phone_country_unsupported",
        )
    if not get_settings().phone_sign_in_enabled:
        raise ServiceUnavailableError(
            "Phone sign-in isn't available yet. Use email or Google.", code="phone_sign_in_off"
        )
    await rate_limit.hit(f"otp:phone:{phone}", limit=3, window_seconds=600)
    await rate_limit.hit(f"otp:phone-day:{phone}", limit=10, window_seconds=86_400)
    code = security.new_otp()
    expires_at = _now() + OTP_TTL
    await db.execute(
        update(OtpCode)
        .where(OtpCode.phone == phone, OtpCode.scope == scope, OtpCode.consumed_at.is_(None))
        .values(consumed_at=_now())
    )
    db.add(OtpCode(phone=phone, scope=scope, code_hash=_otp_hash(phone, code, scope), expires_at=expires_at))
    await db.commit()
    await get_sms_sender().send_otp(phone=phone, code=code)
    return expires_at


async def _consume_otp(db: AsyncSession, *, phone: str, code: str, scope: str = "login") -> None:
    otp = await db.scalar(
        select(OtpCode)
        .where(
            OtpCode.phone == phone,
            OtpCode.scope == scope,
            OtpCode.consumed_at.is_(None),
            OtpCode.expires_at > _now(),
        )
        .order_by(OtpCode.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    invalid = UnauthorizedError("That code is incorrect or has expired.", code="invalid_otp")
    if otp is None:
        raise invalid
    otp.attempts += 1
    if otp.attempts > OTP_MAX_ATTEMPTS:
        otp.consumed_at = _now()
        await db.commit()
        raise invalid
    if not security.constant_time_equals(otp.code_hash, _otp_hash(phone, code, scope)):
        await db.commit()
        raise invalid
    otp.consumed_at = _now()


async def verify_otp(
    db: AsyncSession, *, phone: str, code: str, client: ClientInfo
) -> tuple[User, str, bool]:
    """Returns (user, session token, is_new_user)."""
    await _consume_otp(db, phone=phone, code=code)
    invalid = UnauthorizedError("That code is incorrect or has expired.", code="invalid_otp")
    user = await db.scalar(select(User).where(User.phone == phone))
    is_new = user is None
    if user is None:
        user = User(phone=phone, phone_verified_at=_now())
        db.add(user)
        await db.flush()
        audit.record(db, "auth.register", actor_user_id=user.id, ip=client.ip, data={"method": "otp"})
    elif not user.is_active:
        await db.commit()
        raise invalid
    elif user.phone_verified_at is None:
        user.phone_verified_at = _now()
    token = await create_session(db, user, client)
    await db.commit()
    return user, token, is_new


def _mpin_scope(ctx: SessionContext, phone: str) -> str:
    if ctx.user.phone and ctx.user.phone != phone:
        raise UnprocessableError(
            "Use the mobile number already linked to this account.", code="phone_mismatch"
        )
    return f"mpin:{ctx.session.id}"


async def request_mpin_otp(db: AsyncSession, ctx: SessionContext, phone: str) -> datetime:
    return await request_otp(db, phone=phone, scope=_mpin_scope(ctx, phone))


async def set_mpin(db: AsyncSession, ctx: SessionContext, *, phone: str, code: str, pin: str) -> None:
    if len(set(pin)) == 1 or pin in "012345678901234" or pin in "987654321098765":
        raise UnprocessableError("Choose an MPIN without repeated or consecutive digits.", code="weak_mpin")
    scope = _mpin_scope(ctx, phone)
    await _consume_otp(db, phone=phone, code=code, scope=scope)
    user = await db.scalar(
        select(User).where(User.id == ctx.user.id).with_for_update().execution_options(populate_existing=True)
    )
    assert user is not None
    _mpin_scope(ctx, phone)
    if await db.scalar(select(User.id).where(User.phone == phone, User.id != user.id)):
        await db.commit()
        raise ConflictError("This mobile number is already linked to another account.", code="phone_in_use")
    user.mpin_hash = await asyncio.to_thread(security.hash_password, _secret_input(f"mpin:{user.id}:{pin}"))
    user.phone = phone
    user.phone_verified_at = _now()
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "This mobile number is already linked to another account.", code="phone_in_use"
        ) from exc


async def login_with_mpin(db: AsyncSession, *, phone: str, pin: str, client: ClientInfo) -> tuple[User, str]:
    await rate_limit.hit(f"mpin:phone:{phone}", limit=5, window_seconds=900)
    await rate_limit.hit(f"mpin:phone-day:{phone}", limit=20, window_seconds=86_400)
    user = await db.scalar(select(User).where(User.phone == phone, User.phone_verified_at.is_not(None)))
    pin_hash = user.mpin_hash if user and user.is_active else None
    valid = await asyncio.to_thread(
        security.verify_password, pin_hash, _secret_input(f"mpin:{user.id if user else ''}:{pin}")
    )
    if not user or not valid:
        raise UnauthorizedError(
            "The mobile number or MPIN is incorrect. You can also use an SMS code.", code="invalid_mpin"
        )
    token = await create_session(db, user, client)
    await db.commit()
    return user, token


# --- Google -----------------------------------------------------------------------------


async def login_with_google(
    db: AsyncSession, identity: google.GoogleIdentity, client: ClientInfo
) -> tuple[User, str]:
    user = await db.scalar(select(User).where(User.google_sub == identity.sub))
    if user is None and identity.email and identity.email_verified:
        # Link to an existing account only when Google has verified the address.
        user = await db.scalar(select(User).where(User.email == identity.email))
        if user is not None:
            user.google_sub = identity.sub
            user.email_verified_at = user.email_verified_at or _now()
    if user is None:
        user = User(
            google_sub=identity.sub,
            email=identity.email if identity.email_verified else None,
            email_verified_at=_now() if identity.email_verified else None,
            full_name=(identity.name or "")[:120] or None,
        )
        db.add(user)
        await db.flush()
        audit.record(db, "auth.register", actor_user_id=user.id, ip=client.ip, data={"method": "google"})
    if not user.is_active:
        raise UnauthorizedError("This account is disabled.", code="account_disabled")
    token = await create_session(db, user, client)
    await db.commit()
    return user, token


# --- profile and studio switching -------------------------------------------------------


async def update_profile(db: AsyncSession, user: User, *, full_name: str) -> User:
    user.full_name = full_name
    await db.commit()
    return user


async def set_active_studio(db: AsyncSession, ctx: SessionContext, studio_id: uuid.UUID) -> None:
    member = await db.scalar(
        select(Membership.id).where(
            Membership.user_id == ctx.user.id,
            Membership.studio_id == studio_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    )
    if member is None:
        raise NotFoundError("Studio not found.")
    ctx.session.active_studio_id = studio_id
    await db.commit()


# --- maintenance ------------------------------------------------------------------------


def _rowcount(result: object) -> int:
    return int(getattr(result, "rowcount", 0) or 0)


async def purge_expired(db: AsyncSession) -> dict[str, int]:
    now = _now()
    sessions = await db.execute(
        delete(AuthSession).where(
            or_(AuthSession.expires_at < now, AuthSession.revoked_at < now - timedelta(days=30))
        )
    )
    tokens = await db.execute(delete(AuthToken).where(AuthToken.expires_at < now - timedelta(days=1)))
    otps = await db.execute(delete(OtpCode).where(OtpCode.expires_at < now - timedelta(days=1)))
    signups = await db.execute(
        delete(PendingSignup).where(PendingSignup.expires_at < now - timedelta(days=1))
    )
    return {
        "sessions": _rowcount(sessions),
        "tokens": _rowcount(tokens),
        "otps": _rowcount(otps),
        "signups": _rowcount(signups),
    }


async def studio_count(db: AsyncSession, user_id: uuid.UUID) -> int:
    return int(
        await db.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.user_id == user_id, Membership.status == MembershipStatus.ACTIVE)
        )
        or 0
    )


# --- the signed-in user's summary (/auth/me) -----------------------------------------------


def _user_out(user: User) -> schemas.UserOut:
    return schemas.UserOut(
        id=user.id,
        email=user.email,
        email_verified=user.email_verified_at is not None,
        phone=user.phone,
        full_name=user.full_name,
        has_password=user.password_hash is not None,
        has_google=user.google_sub is not None,
        has_mpin=user.mpin_hash is not None,
        is_superadmin=user.is_superadmin,
    )


async def _letterhead_ready(db: AsyncSession, studio_id: uuid.UUID, country: str) -> bool:
    """India: a letterhead with its state (GST needs it). Elsewhere: one with an address."""
    from app.features.billing.models import BusinessProfile

    filled = (
        BusinessProfile.state_code.is_not(None)
        if region_of(country).gst
        else BusinessProfile.address.is_not(None)
    )
    return bool(
        await db.scalar(
            select(BusinessProfile.id).where(BusinessProfile.studio_id == studio_id, filled).limit(1)
        )
    )


async def _payments_ready(db: AsyncSession, studio_id: uuid.UUID) -> bool:
    """A letterhead tells clients how to pay: a UPI ID or bank details."""
    from app.features.billing.models import BusinessProfile

    return bool(
        await db.scalar(
            select(BusinessProfile.id)
            .where(
                BusinessProfile.studio_id == studio_id,
                (BusinessProfile.upi_id.is_not(None)) | (BusinessProfile.bank_details.is_not(None)),
            )
            .limit(1)
        )
    )


async def build_me(db: AsyncSession, user: User, active_studio_id: object) -> schemas.MeOut:
    active = None
    if active_studio_id is not None:
        row = (
            await db.execute(
                select(Studio, Membership)
                .join(Membership, Membership.studio_id == Studio.id)
                .where(
                    Studio.id == active_studio_id,
                    Membership.user_id == user.id,
                    Membership.status == MembershipStatus.ACTIVE,
                )
            )
        ).one_or_none()
        if row is not None:
            studio, membership = row
            role = Role(membership.role)
            region = region_of(studio.country)
            active = schemas.ActiveStudioOut(
                id=studio.id,
                name=studio.name,
                role=role,
                capabilities=capabilities_for(role, membership.capabilities),
                onboarding_completed=studio.onboarding_completed_at is not None,
                country=region.country,
                currency=region.currency,
                timezone=studio.timezone,
                letterhead_ready=await _letterhead_ready(db, studio.id, studio.country),
                payments_ready=await _payments_ready(db, studio.id),
            )
    return schemas.MeOut(
        user=_user_out(user),
        active_studio=active,
        studio_count=await studio_count(db, user.id),
    )
