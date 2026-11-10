"""Procrastinate application (ADR 0003). Workers run with:

uv run procrastinate --app=app.jobs.app.job_app worker   (all queues; see deploy/docker-compose.yml)
"""

import procrastinate

from app.core.config import get_settings
from app.core.observability import init_sentry


def _psycopg_dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


job_app = procrastinate.App(
    connector=procrastinate.PsycopgConnector(conninfo=_psycopg_dsn(get_settings().database_url)),
    import_paths=["app.jobs.tasks"],
)

init_sentry(get_settings(), "worker")
