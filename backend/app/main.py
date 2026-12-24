"""FastAPI application factory. Run with:

uv run uvicorn app.main:app --reload            (development)
uvicorn app.main:app --proxy-headers --forwarded-allow-ips=<lb ips>   (production)
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from app.api.router import build_api_router
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    OriginCheckMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.observability import init_sentry
from app.database.session import dispose_engine, init_engine
from app.features.assistant import runtime
from app.features.assistant.provider import preload_assistant
from app.features.health.router import router as health_router
from app.integrations.google_drive import close_http


def _operation_id(route: APIRoute) -> str:
    # Stable, readable operation IDs for the generated TypeScript client.
    tag = str(route.tags[0]).replace(" ", "_") if route.tags else "api"
    return f"{tag}_{route.name}"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)
    init_sentry(settings, "api")
    runtime.install_sql_timing(init_engine(settings).sync_engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        runtime.install_sql_timing(init_engine(settings).sync_engine)
        if settings.assistant_backend == "ollama" and settings.ollama_assistant_keep_alive != 0:
            runtime.ready = False
        warmup = (
            asyncio.create_task(preload_assistant(settings))
            if settings.assistant_backend == "ollama" and settings.ollama_assistant_keep_alive != 0
            else None
        )
        try:
            if settings.jobs_eager:
                yield
                from app.jobs.queue import drain_background

                await drain_background()  # finish background eager jobs before the engine closes
            else:
                from app.jobs.app import job_app

                async with job_app.open_async():  # lets requests enqueue jobs (ADR 0003)
                    yield
        finally:
            await close_http()
            if warmup:
                warmup.cancel()
                with suppress(asyncio.CancelledError):
                    await warmup
            await dispose_engine()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
        generate_unique_id_function=_operation_id,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(build_api_router(settings))

    # Middleware runs outermost-last-added: request context wraps everything.
    app.add_middleware(
        OriginCheckMiddleware,
        allowed_origins=[settings.frontend_url, *settings.cors_origins],
        exempt_prefixes=("/api/v1/webhooks/",),
    )
    app.add_middleware(
        BodySizeLimitMiddleware,
        max_bytes=settings.max_request_body_bytes,
        # Storage uploads stream to disk; guest selfies are size-checked in the endpoint.
        exempt_prefixes=("/api/v1/storage/local/", "/api/v1/guest/"),
        path_limits={
            "/api/v1/invitation-sites/photo-upload": 9 * 1024 * 1024,
            "/api/v1/invitation-video/template": 48 * 1024 * 1024,
            "/api/v1/invitation-video/render": 44 * 1024 * 1024,
        },
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
        max_age=600,
    )
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.is_production)
    app.add_middleware(RequestContextMiddleware)
    return app


app = create_app()
