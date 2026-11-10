import structlog
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.database.session import ping

router = APIRouter(tags=["health"])
log = structlog.get_logger(__name__)


class HealthOut(BaseModel):
    status: str
    database: str | None = None


@router.get("/health", response_model=HealthOut)
async def liveness() -> HealthOut:
    """Process is up. Used by the container orchestrator's liveness probe."""
    return HealthOut(status="ok")


@router.get("/health/ready", response_model=HealthOut, responses={503: {"model": HealthOut}})
async def readiness() -> HealthOut | JSONResponse:
    """Ready to serve: the database answers. Used by the load balancer."""
    try:
        await ping()
    except Exception as exc:
        log.error("readiness_db_failed", error_type=type(exc).__name__)
        return JSONResponse(status_code=503, content={"status": "unavailable", "database": "down"})
    return HealthOut(status="ok", database="up")
