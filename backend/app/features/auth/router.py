from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError
from app.features.auth import schemas, service
from app.features.auth.cookies import clear_auth_cookies, set_auth_cookies
from app.features.auth.dependencies import ClientInfoDep, CurrentSession, DbSession
from app.features.auth.models import User
from app.integrations import google

router = APIRouter(prefix="/auth", tags=["auth"])

_GOOGLE_COOKIE = "g_oauth"
_GOOGLE_COOKIE_PATH = "/api/v1/auth/google"


async def _signed_in(db: DbSession, response: Response, user: User, token: str) -> schemas.MeOut:
    set_auth_cookies(response, token)
    ctx = await service.resolve_session(db, token)
    assert ctx is not None
    return await service.build_me(db, user, ctx.session.active_studio_id)


@router.post(
    "/register",
    response_model=schemas.MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit.limit_by_ip("register", limit=20, window_seconds=3600))],
)
async def register(body: schemas.RegisterRequest, db: DbSession) -> schemas.MessageOut:
    """Always "check your email": the link finishes sign-up (or, for an email that already has
    an account, that inbox is told so). No account or session exists until the link is opened."""
    await service.register_with_password(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        studio_name=body.studio_name,
        country=body.country,
        next_path=body.next,
    )
    return schemas.MessageOut(message="Check your email for a link to finish creating your account.")


@router.post(
    "/register/confirm",
    response_model=schemas.SignupConfirmOut,
    dependencies=[Depends(rate_limit.limit_by_ip("register-confirm", limit=30, window_seconds=3600))],
)
async def register_confirm(
    body: schemas.SignupConfirmRequest, response: Response, db: DbSession, client: ClientInfoDep
) -> schemas.SignupConfirmOut:
    user, token, pending = await service.confirm_signup(db, token=body.token, client=client)
    me = await _signed_in(db, response, user, token)
    return schemas.SignupConfirmOut(
        me=me, studio_name=pending.studio_name, country=pending.country, next=pending.next_path
    )


@router.post(
    "/login",
    response_model=schemas.MeOut,
    dependencies=[Depends(rate_limit.limit_by_ip("login", limit=30, window_seconds=900))],
)
async def login(
    body: schemas.LoginRequest, response: Response, db: DbSession, client: ClientInfoDep
) -> schemas.MeOut:
    user, token = await service.login_with_password(
        db, email=body.email, password=body.password, client=client
    )
    return await _signed_in(db, response, user, token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(ctx: CurrentSession, db: DbSession, response: Response) -> Response:
    await service.revoke_session(db, ctx.session)
    clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=schemas.MeOut)
async def me(ctx: CurrentSession, db: DbSession) -> schemas.MeOut:
    return await service.build_me(db, ctx.user, ctx.session.active_studio_id)


@router.patch("/me", response_model=schemas.MeOut)
async def update_me(body: schemas.ProfileUpdate, ctx: CurrentSession, db: DbSession) -> schemas.MeOut:
    await service.update_profile(db, ctx.user, full_name=body.full_name)
    return await service.build_me(db, ctx.user, ctx.session.active_studio_id)


@router.put("/active-studio", response_model=schemas.MeOut)
async def switch_studio(
    body: schemas.ActiveStudioRequest, ctx: CurrentSession, db: DbSession
) -> schemas.MeOut:
    await service.set_active_studio(db, ctx, body.studio_id)
    return await service.build_me(db, ctx.user, ctx.session.active_studio_id)


@router.post(
    "/password-reset/request",
    response_model=schemas.MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit.limit_by_ip("reset", limit=20, window_seconds=3600))],
)
async def password_reset_request(body: schemas.PasswordResetRequest, db: DbSession) -> schemas.MessageOut:
    await service.request_password_reset(db, email=body.email)
    return schemas.MessageOut(message="If an account exists for that email, we've sent a reset link.")


@router.post(
    "/password-reset/confirm",
    response_model=schemas.MessageOut,
    dependencies=[Depends(rate_limit.limit_by_ip("reset-confirm", limit=20, window_seconds=3600))],
)
async def password_reset_confirm(
    body: schemas.PasswordResetConfirm, db: DbSession, response: Response
) -> schemas.MessageOut:
    await service.reset_password(db, token=body.token, password=body.password)
    clear_auth_cookies(response)
    return schemas.MessageOut(message="Password updated. Sign in with your new password.")


@router.post(
    "/email/verify",
    response_model=schemas.MessageOut,
    dependencies=[Depends(rate_limit.limit_by_ip("verify", limit=30, window_seconds=3600))],
)
async def email_verify(body: schemas.EmailVerifyRequest, db: DbSession) -> schemas.MessageOut:
    await service.verify_email(db, token=body.token)
    return schemas.MessageOut(message="Email confirmed.")


@router.post("/email/resend", response_model=schemas.MessageOut, status_code=status.HTTP_202_ACCEPTED)
async def email_resend(ctx: CurrentSession, db: DbSession) -> schemas.MessageOut:
    await service.resend_verification(db, ctx.user)
    return schemas.MessageOut(message="We've sent a new confirmation link.")


@router.post(
    "/otp/request",
    response_model=schemas.MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit.limit_by_ip("otp", limit=20, window_seconds=3600))],
)
async def otp_request(body: schemas.OtpRequest, db: DbSession) -> schemas.MessageOut:
    expires_at = await service.request_otp(db, phone=body.phone)
    return schemas.MessageOut(message="We've sent a 6-digit code by SMS.", expires_at=expires_at)


@router.post(
    "/otp/verify",
    response_model=schemas.MeOut,
    dependencies=[Depends(rate_limit.limit_by_ip("otp-verify", limit=30, window_seconds=900))],
)
async def otp_verify(
    body: schemas.OtpVerifyRequest, response: Response, db: DbSession, client: ClientInfoDep
) -> schemas.MeOut:
    user, token, _ = await service.verify_otp(db, phone=body.phone, code=body.code, client=client)
    return await _signed_in(db, response, user, token)


@router.post(
    "/mpin/request",
    response_model=schemas.MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit.limit_by_ip("mpin-otp", limit=20, window_seconds=3600))],
)
async def mpin_request(body: schemas.OtpRequest, ctx: CurrentSession, db: DbSession) -> schemas.MessageOut:
    expires_at = await service.request_mpin_otp(db, ctx, body.phone)
    return schemas.MessageOut(message="We've sent a 6-digit code by SMS.", expires_at=expires_at)


@router.put(
    "/mpin",
    response_model=schemas.MeOut,
    dependencies=[Depends(rate_limit.limit_by_ip("mpin-setup", limit=30, window_seconds=900))],
)
async def mpin_setup(body: schemas.MpinSetupRequest, ctx: CurrentSession, db: DbSession) -> schemas.MeOut:
    await service.set_mpin(db, ctx, phone=body.phone, code=body.code, pin=body.pin)
    return await service.build_me(db, ctx.user, ctx.session.active_studio_id)


@router.post(
    "/mpin/login",
    response_model=schemas.MeOut,
    dependencies=[Depends(rate_limit.limit_by_ip("mpin-login", limit=30, window_seconds=900))],
)
async def mpin_login(
    body: schemas.MpinLoginRequest, response: Response, db: DbSession, client: ClientInfoDep
) -> schemas.MeOut:
    user, token = await service.login_with_mpin(db, phone=body.phone, pin=body.pin, client=client)
    return await _signed_in(db, response, user, token)


@router.get("/methods", response_model=schemas.SignInMethods)
async def sign_in_methods() -> schemas.SignInMethods:
    settings = get_settings()
    return schemas.SignInMethods(google=google.is_configured(settings), phone=settings.phone_sign_in_enabled)


@router.get(
    "/google/start",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    dependencies=[Depends(rate_limit.limit_by_ip("google-auth", limit=60, window_seconds=600))],
)
async def google_start() -> RedirectResponse:
    settings = get_settings()
    if not google.is_configured(settings):
        raise ServiceUnavailableError("Google sign-in isn't set up yet.", code="google_not_configured")
    state, nonce, verifier = security.new_token(), security.new_token(), security.new_token()
    response = RedirectResponse(
        google.authorization_url(settings, state=state, nonce=nonce, verifier=verifier),
        status_code=status.HTTP_302_FOUND,
    )
    response.set_cookie(
        _GOOGLE_COOKIE,
        security.sign_payload(
            settings.secret_key.get_secret_value(),
            {"state": state, "nonce": nonce, "verifier": verifier},
            ttl_seconds=600,
        ),
        max_age=600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=_GOOGLE_COOKIE_PATH,
    )
    return response


@router.get(
    "/google/callback",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    dependencies=[Depends(rate_limit.limit_by_ip("google-auth", limit=60, window_seconds=600))],
)
async def google_callback(
    request: Request,
    db: DbSession,
    client: ClientInfoDep,
    code: Annotated[str | None, Query(max_length=2048)] = None,
    state: Annotated[str | None, Query(max_length=200)] = None,
    error: Annotated[str | None, Query(max_length=200)] = None,
) -> RedirectResponse:
    settings = get_settings()
    failure = RedirectResponse(f"{settings.frontend_url}/login?error=google", status_code=302)
    failure.delete_cookie(_GOOGLE_COOKIE, path=_GOOGLE_COOKIE_PATH)
    saved = security.verify_signed_payload(
        settings.secret_key.get_secret_value(), request.cookies.get(_GOOGLE_COOKIE, "")
    )
    if (
        error
        or not code
        or not state
        or saved is None
        or not security.constant_time_equals(state, str(saved.get("state", "")))
        or not google.is_configured(settings)
    ):
        return failure
    try:
        identity = await google.exchange_code(
            settings, code=code, verifier=str(saved["verifier"]), nonce=str(saved["nonce"])
        )
        _user, token = await service.login_with_google(db, identity, client)
    except ServiceUnavailableError, UnauthorizedError:
        return failure
    ctx = await service.resolve_session(db, token)
    destination = "/dashboard" if ctx and ctx.session.active_studio_id else "/onboarding"
    response = RedirectResponse(f"{settings.frontend_url}{destination}", status_code=302)
    response.delete_cookie(_GOOGLE_COOKIE, path=_GOOGLE_COOKIE_PATH)
    set_auth_cookies(response, token)
    return response
