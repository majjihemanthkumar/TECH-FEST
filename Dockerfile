# =============================================================================
# POLYTECHFEST 2026–27 — PRODUCTION DOCKERFILE
# Multi-stage lightweight build using official Python 3.12/3.13 slim base
# =============================================================================

FROM python:3.12-slim-bookworm AS builder

# Set build environment
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install UV package manager
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:${PATH}"

# Install dependencies into virtualenv
COPY pyproject.toml .
RUN uv venv /opt/venv && \
    . /opt/venv/bin/activate && \
    uv pip install --no-cache -r pyproject.toml

# =============================================================================
# Runtime Stage
# =============================================================================
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_ENV=production

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-privileged application user
RUN groupadd -g 1001 polyfest && \
    useradd -u 1001 -g polyfest -s /bin/bash -m polyfest

WORKDIR /app

# Copy virtualenv from builder
COPY --from=builder /opt/venv /opt/venv

# Copy application source code
COPY --chown=polyfest:polyfest . /app

# Create persistent storage directories with correct ownership
RUN mkdir -p /app/uploads/public/qr_codes/certificates \
             /app/uploads/private/registrations \
             /app/uploads/private/projects \
             /app/backups && \
    chown -R polyfest:polyfest /app/uploads /app/backups

USER polyfest

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# Production entrypoint with automated migration check and single-worker default
# (Single-worker mode ensures in-process BackgroundWorker and RateLimiter registries are unified)
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${UVICORN_WORKERS:-1} --proxy-headers"]
