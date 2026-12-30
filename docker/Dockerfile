# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Builder stage: install Poetry and resolve dependencies.
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    POETRY_VERSION=2.5.4 \
    POETRY_VIRTUALENVS_CREATE=false

RUN pip install "poetry==${POETRY_VERSION}"

WORKDIR /app

# Copy dependency manifests first for better layer caching.
COPY pyproject.toml ./
COPY poetry.lock* ./

# Install runtime dependencies only (no dev group).
RUN poetry install --no-interaction --no-ansi --no-root --only main

# ---------------------------------------------------------------------------
# Runtime stage: minimal, non-root user, healthcheck.
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Create a non-root user.
RUN addgroup --system app && adduser --system --ingroup app app

# curl is used by the healthcheck; gcc/libpq not needed (psycopg2-binary).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy the resolved environment from the builder.
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code.
COPY --chown=app:app . .

RUN chmod +x scripts/entrypoint.sh scripts/healthcheck.sh

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["scripts/healthcheck.sh"]

ENTRYPOINT ["./scripts/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
