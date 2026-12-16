"""Development and test helpers. Mounted only when `settings.dev_tools_enabled` (console email in
development/test); never in staging or production."""

from datetime import datetime

import httpx
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, SecretStr
from sqlalchemy import select

from app.core import crypto
from app.core.config import Settings
from app.features.auth.dependencies import DbSession
from app.features.media.models import DriveConnection, DriveStatus
from app.features.studios.dependencies import CurrentStudio
from app.integrations import fake_google, google_drive
from app.integrations.messaging import OUTBOX

router = APIRouter(prefix="/dev", tags=["dev"], include_in_schema=False)


class OutboxItem(BaseModel):
    channel: str
    to: str
    subject: str
    body: str
    sent_at: datetime


@router.get("/outbox", response_model=list[OutboxItem])
async def outbox() -> list[OutboxItem]:
    """Messages the console email/SMS senders would have delivered, newest first."""
    return [OutboxItem(**vars(m)) for m in reversed(OUTBOX)]


# --- In-memory Google Drive for local end-to-end runs (DRIVE_FAKE) --------------------------------

drive_router = APIRouter(prefix="/dev/drive", tags=["dev"], include_in_schema=False)
FAKE_DRIVE_EMAIL = "studio@fake-drive.test"


def install_fake_drive(settings: Settings) -> None:
    """Points every Drive call at one in-memory Drive. Upload sessions are opened on this API, so the
    browser sends bytes to `/api/v1/dev/drive/s/...` the way it would to Google."""
    fake = fake_google.FakeGoogle(session_base=settings.api_public_url.rstrip("/") + "/api/v1/dev/drive/s/")
    fake_google.set_current(fake)
    google_drive.TEST_TRANSPORT = httpx.MockTransport(fake.handle)
    settings.google_client_id = settings.google_client_id or "fake-client"
    settings.google_client_secret = settings.google_client_secret or SecretStr("fake-secret")


@drive_router.put("/s/{session_id}")
async def fake_drive_upload(session_id: str, request: Request) -> Response:
    """A chunk (or a `bytes */size` status check) sent to a fake Drive upload session."""
    fake = fake_google.google()
    headers = {"Content-Range": request.headers.get("content-range", "")}
    reply = fake.handle(
        httpx.Request("PUT", fake.session_base + session_id, content=await request.body(), headers=headers)
    )
    out = {k: v for k, v in reply.headers.items() if k.lower() in ("range", "content-type")}
    return Response(reply.content, status_code=reply.status_code, headers=out)


@drive_router.post("/connect", status_code=204)
async def fake_drive_connect(studio: CurrentStudio, db: DbSession) -> Response:
    """Connects the in-memory Drive to the signed-in studio (instead of Google's consent screen)."""
    exists = await db.scalar(
        select(DriveConnection.id).where(
            DriveConnection.studio_id == studio.studio_id, DriveConnection.google_email == FAKE_DRIVE_EMAIL
        )
    )
    if exists is None:
        has_default = await db.scalar(
            select(DriveConnection.id).where(
                DriveConnection.studio_id == studio.studio_id, DriveConnection.is_default.is_(True)
            )
        )
        db.add(
            DriveConnection(
                studio_id=studio.studio_id,
                google_email=FAKE_DRIVE_EMAIL,
                refresh_token_encrypted=crypto.encrypt("fake-refresh"),
                is_default=has_default is None,
                status=DriveStatus.ACTIVE,
                connected_by=studio.user.id,
            )
        )
        await db.commit()
    return Response(status_code=204)
