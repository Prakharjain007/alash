from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import get_settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import client_ip
from app.database.session import get_db
from app.features.auth import service
from app.features.auth.cookies import csrf_for

DbSession = Annotated[AsyncSession, Depends(get_db)]

_UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


def client_info(request: Request) -> service.ClientInfo:
    return service.ClientInfo(ip=client_ip(request), user_agent=request.headers.get("user-agent"))


def session_token(request: Request) -> str | None:
    return request.cookies.get(get_settings().session_cookie_name)


async def optional_session(request: Request, db: DbSession) -> service.SessionContext | None:
    token = session_token(request)
    if not token:
        return None
    return await service.resolve_session(db, token)


async def require_session(request: Request, db: DbSession) -> service.SessionContext:
    token = session_token(request)
    ctx = await service.resolve_session(db, token) if token else None
    if ctx is None:
        raise UnauthorizedError()
    if request.method in _UNSAFE:
        sent = request.headers.get("x-csrf-token", "")
        if not (token and sent and security.constant_time_equals(sent, csrf_for(token))):
            raise ForbiddenError(
                "Your session check failed. Refresh the page and try again.", code="csrf_failed"
            )
    return ctx


CurrentSession = Annotated[service.SessionContext, Depends(require_session)]
OptionalSession = Annotated[service.SessionContext | None, Depends(optional_session)]
ClientInfoDep = Annotated[service.ClientInfo, Depends(client_info)]
