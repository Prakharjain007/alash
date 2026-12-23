"""Application errors and the single error response format.

Every error leaves the API as:
    {"error": {"code": "...", "message": "...", "details": ..., "request_id": "..."}}
Internal details (SQL, stack traces, hostnames) are logged, never returned.
"""

from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

log = structlog.get_logger(__name__)


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    message = "The request could not be processed."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.message
        self.code = code or self.code
        self.details = details
        self.headers = headers
        super().__init__(self.message)


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthenticated"
    message = "Please sign in to continue."


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"
    message = "You don't have permission to do this."


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    message = "Not found."


class PlanFeatureLockedError(AppError):
    """The studio's plan doesn't include this feature. `details` names the feature and the plan
    that unlocks it, so the UI can show its upgrade prompt."""

    status_code = 403
    code = "plan_feature_locked"


class PlanLimitReachedError(AppError):
    """A count-based plan limit is used up. `details` carries the limit, what's used and the plan
    with more room."""

    status_code = 409
    code = "plan_limit_reached"


class AiCreditsExhaustedError(AppError):
    """The studio has no AI credits left this month and no add-on credits. `details` carries the
    reset date and either the add-on pack to buy or the plan to upgrade to."""

    status_code = 409
    code = "ai_credits_exhausted"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    message = "This conflicts with existing data."


class UnprocessableError(AppError):
    status_code = 422
    code = "validation_error"
    message = "Some fields are invalid."


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "payload_too_large"
    message = "The request body is too large."


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"
    message = "Too many attempts. Please wait and try again."

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(headers={"Retry-After": str(retry_after_seconds)})


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "service_unavailable"
    message = "A required service is unavailable. Please try again shortly."


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: Any | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(code=code, message=message, details=details, request_id=_request_id(request))
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"), headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            log.error("app_error", code=exc.code, message=exc.message)
        return error_response(request, exc.status_code, exc.code, exc.message, exc.details, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(p) for p in err.get("loc", ()) if p != "body"),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type"),
            }
            for err in exc.errors()
        ]
        problems = [_explain(err) for err in exc.errors()[:3]]
        message = "Check these: " + "; ".join(problems) + "." if problems else "Some fields are invalid."
        return error_response(request, 422, "validation_error", message, details)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        codes = {404: "not_found", 405: "method_not_allowed", 401: "unauthenticated"}
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return error_response(
            request,
            exc.status_code,
            codes.get(exc.status_code, "http_error"),
            message,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled_error", error_type=type(exc).__name__)
        return error_response(request, 500, "internal_error", "Something went wrong on our side.")


def _rupees(paise: object) -> str:
    """The limit in the signed-in studio's currency: "Rs. 10,00,00,000" (India) or "$1,000,000" (US)."""
    from app.core.region import format_money, request_country

    minor = int(paise) if isinstance(paise, int | float) else 0
    return format_money(minor - minor % 100, request_country.get(), decimals=False)


def _explain(err: Any) -> str:
    """One validation error in words a studio understands: which field, and what is wrong."""
    path = [p for p in err.get("loc", ()) if p != "body"]
    words: list[str] = []
    for part in path:
        if isinstance(part, int):
            words.append(f"{part + 1}")
        else:
            words.append(str(part).removesuffix("_paise").replace("_", " "))
    field = " ".join(words).strip().capitalize() or "A field"
    msg = str(err.get("msg", "is not valid")).removeprefix("Value error, ")
    ctx = err.get("ctx") or {}
    name = str(path[-1]) if path else ""
    if name.endswith("_paise") and err.get("type") in ("less_than_equal", "less_than") and "le" in ctx:
        msg = f"can be at most {_rupees(ctx['le'])}"
    elif name.endswith("_paise") and err.get("type") in ("greater_than_equal", "greater_than"):
        msg = "can't be negative"
    elif err.get("type") == "missing":
        msg = "is required"
    else:
        msg = msg[0].lower() + msg[1:] if msg else msg
    return f"{field} {msg}"
