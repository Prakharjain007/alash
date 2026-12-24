"""Test setup: an isolated PostgreSQL database rebuilt from Alembic migrations once per run,
and truncated between tests. Never point TEST_DATABASE_URL at a real environment."""

import os
import subprocess
import sys
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://studio@localhost:5433/studio_test"
)
if "test" not in TEST_DATABASE_URL.rsplit("/", 1)[-1]:
    raise RuntimeError("Refusing to run tests against a database whose name doesn't contain 'test'")

os.environ.update(
    {
        "ENV": "test",
        "DATABASE_URL": TEST_DATABASE_URL,
        "SECRET_KEY": "test-secret-key-that-is-long-enough-for-hmac-0123456789",
        "COOKIE_SECURE": "false",
        "EMAIL_PROVIDER": "console",
        "SMS_PROVIDER": "console",
        "STORAGE_PROVIDER": "local",
        "STORAGE_LOCAL_DIR": tempfile.mkdtemp(prefix="studio-test-storage-"),
        "FRONTEND_URL": "http://localhost:3000",
        "API_PUBLIC_URL": "http://testserver",
        "CORS_ORIGINS": '["http://localhost:3000"]',
        "LOG_JSON": "false",
        "LOG_LEVEL": "WARNING",
        "RATE_LIMIT_ENABLED": "true",
        "GOOGLE_CLIENT_ID": "",
        "GOOGLE_CLIENT_SECRET": "",
        # Payments are faked per test; a developer's Razorpay test keys must never be called.
        "RAZORPAY_KEY_ID": "",
        "RAZORPAY_KEY_SECRET": "",
        "RAZORPAY_WEBHOOK_SECRET": "",
        "DB_POOL_SIZE": "5",
        "JOBS_EAGER": "true",
        "JOBS_EAGER_BACKGROUND": "false",  # jobs finish inside the request, whatever the local .env says
        "STORAGE_LOCAL_UPLOAD_URL": "",
        # the deterministic mock engine, whatever the local .env uses
        "FACE_PROVIDER": "mock",
        "FACE_MODEL_VERSION": "mock-v1",
        "FACE_THRESHOLD_SURE": "0.45",
        "FACE_THRESHOLD_MAYBE": "0.33",
    }
)

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.database.session import get_engine  # noqa: E402
from app.integrations import messaging  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
_KEEP_TABLES = {"alembic_version", "plans", "ai_packs"}  # seeded catalogue


def pytest_sessionstart(session: pytest.Session) -> None:
    """Rebuild the test schema from migrations (this also tests the migrations)."""
    sync_url = TEST_DATABASE_URL.replace("+asyncpg", "+psycopg")
    from sqlalchemy import create_engine

    engine = create_engine(sync_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env={**os.environ, "DATABASE_URL": TEST_DATABASE_URL},
        check=True,
        capture_output=True,
    )


@pytest.fixture(autouse=True)
def _fake_google(request: pytest.FixtureRequest) -> Iterator[None]:
    """Every test talks to the in-memory Google (uploads now go straight to Drive), except modules
    that set OWN_GOOGLE_MOCK because they mock Google's HTTP with respx themselves."""
    from tests import fake_google

    if getattr(request.module, "OWN_GOOGLE_MOCK", False):
        yield
        return
    with fake_google.google().active():
        yield


@pytest.fixture(autouse=True)
async def _clean_database() -> AsyncIterator[None]:
    from app.integrations import google_drive
    from tests import fake_google

    fake_google.reset()  # each test gets an empty in-memory Google
    google_drive._TOKEN_CACHE.clear()  # and no access token left over from the last one
    yield
    async with get_engine().begin() as conn:
        tables = (
            (await conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")))
            .scalars()
            .all()
        )
        targets = [t for t in tables if t not in _KEEP_TABLES]
        await conn.execute(text(f"TRUNCATE {', '.join(targets)} RESTART IDENTITY CASCADE"))
    messaging.OUTBOX.clear()


class Api(httpx.AsyncClient):
    """Test client with its own cookie jar that echoes the CSRF cookie like the frontend does."""

    async def send(self, request: httpx.Request, **kwargs: object) -> httpx.Response:  # type: ignore[override]
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and "x-csrf-token" not in request.headers:
            token = self.cookies.get(get_settings().csrf_cookie_name)
            if token:
                request.headers["X-CSRF-Token"] = token
        return await super().send(request, **kwargs)  # type: ignore[arg-type]


ClientFactory = Callable[[], Awaitable[Api]]


@pytest.fixture
async def make_client() -> AsyncIterator[ClientFactory]:
    clients: list[Api] = []

    async def factory() -> Api:
        client = Api(transport=httpx.ASGITransport(app=app), base_url="http://testserver")
        clients.append(client)
        return client

    yield factory
    for client in clients:
        await client.aclose()


@pytest.fixture
async def client(make_client: ClientFactory) -> Api:
    return await make_client()
