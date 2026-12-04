# One Dockerfile for every Python service of the CRM Copilot (module 12).
# The build context is the repo root, because the services import earlier modules' packages.
#
#   docker build -f modules/12-docker-compose-app/lab/Dockerfile \
#     --build-arg LAB=11-microservices --build-arg PACKAGE=prediction-service -t crm-copilot/prediction .
#
# LAB is the uv workspace the package lives in; PACKAGE is the workspace member to install.
# `docker compose build` passes both for each service (see compose.yaml).

# ── Stage 1: build one service's virtual environment with uv ───────────────────
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS build
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/.venv
ARG LAB
ARG PACKAGE

# Every lab's sources (small: .dockerignore drops .venv, outputs, caches and data).
COPY modules /src/modules
WORKDIR /src/modules/${LAB}/lab
# Only this package and its own dependencies: prediction gets LightGBM, the gateway does not.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --package ${PACKAGE}

# The course's lessons, for the course_docs index and the course MCP server.
RUN mkdir -p /docs/modules && for d in /src/modules/*/; do \
      mkdir -p "/docs/modules/$(basename "$d")" && cp "$d/README.md" "/docs/modules/$(basename "$d")/"; \
    done

# ── Stage 2: the runtime image — no uv, no build tools, no source tree ─────────
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
# libgomp1: the OpenMP runtime LightGBM needs (about 1 MB; the slim base does not have it).
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /data/models /data/hf && chown -R app /data
# /data/models and /data/hf exist here, owned by app: a new named volume copies this ownership.
COPY --from=build /app/.venv /app/.venv
# Data and text the services read: the scenarios, the prompts, and the course itself.
COPY scenarios /app/scenarios
COPY README.md /app/README.md
COPY assessment/README.md /app/assessment/README.md
COPY --from=build /docs/modules /app/modules
COPY modules/06-rag-scripts/lab/prompts/answer.md /app/prompts/answer.md
COPY modules/11-microservices/lab/services/crm-api/prompts /app/prompts/crm-api

ENV PATH=/app/.venv/bin:$PATH \
    HOME=/data \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER app
WORKDIR /data
# No CMD here: compose.yaml says which command each service runs (serve, seed, train, index…).
