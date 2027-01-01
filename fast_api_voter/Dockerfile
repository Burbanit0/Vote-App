# Vote Lab backend — FastAPI (ASGI), served by uvicorn. Dev image.
FROM python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85

# uv (Lot 1, PLAN_SOLIDITE_TECHNIQUE.md): faster, reproducible installs than
# pip. Binary copied from Astral's distroless image rather than `pip install
# uv`, so the bootstrap doesn't need pip at all.
COPY --from=ghcr.io/astral-sh/uv:0.13.17@sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9 /uv /usr/local/bin/uv

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies first (better layer caching). Dev tools too, so `docker
# compose exec backend pytest` works — this is the dev image; production is the
# repo-root Dockerfile. From the lock (requirements.txt + requirements-dev.txt
# compiled together), like CI and the production image: the audited versions,
# not whatever is newest on the day the image is built.
COPY requirements-dev.lock.txt ./
RUN uv pip install --system --no-cache --require-hashes -r requirements-dev.lock.txt

# Copy the application code.
COPY . .

# Environment: development | testing | production.
ENV APP_ENV=development

# Port the FastAPI app listens on.
EXPOSE 4434

# Run as a non-root user (hardening). The app binds 4434 (> 1024) and writes
# nothing under root-owned paths, so an unprivileged user is sufficient.
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser

# Liveness: /api/v2/health returns 200 healthy / 503 degraded (urlopen raises on
# 503 → non-zero exit → unhealthy). Stdlib only, no curl needed.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:4434/api/v2/health')"]

# uvicorn serves the whole API (FastAPI app at api.main:app).
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "4434"]
