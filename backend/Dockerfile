# API and worker image. Not built locally yet (Docker isn't installed on the dev machine).
#   API:    docker run IMAGE
#   Worker: docker run IMAGE uv run procrastinate --app=app.jobs.app.job_app worker
#   Migrate: docker run IMAGE uv run alembic upgrade head
FROM python:3.14-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# The runtime user has no home directory, so uv must not try to create a cache there
ENV UV_NO_CACHE=1
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
WORKDIR /app
# Pango, HarfBuzz and fontconfig for WeasyPrint (billing PDFs, ADR 0016). Fonts are bundled in app/assets.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fontconfig ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY app ./app
COPY scripts ./scripts
RUN useradd --system --uid 10001 api && chown -R api /app
USER api

EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
# API_WORKERS: API processes (each uses one core and up to DB_POOL_SIZE + DB_MAX_OVERFLOW
# database connections); keep workers x 20 + the job worker under the database's connection limit.
# FORWARDED_ALLOW_IPS must list the load balancer / web tier addresses in each environment.
CMD ["sh", "-c", "uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=${FORWARDED_ALLOW_IPS:-127.0.0.1} --workers ${API_WORKERS:-2}"]
