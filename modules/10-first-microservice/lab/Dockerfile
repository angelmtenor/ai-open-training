# crm-api image. Build from the repo root (the lab needs modules 01 and 03 and the scenario data):
#   docker build -f modules/10-first-microservice/lab/Dockerfile -t crm-api:dev .
# or simply: make docker-build

# ── Stage 1: build the virtual environment with uv ─────────────────────────────
# A pinned base: the tag says which Python, the digest makes it byte-for-byte reproducible.
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS build
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /src/modules/10-first-microservice/lab

# Dependencies first: this layer is rebuilt only when the lock file or modules 01/03 change.
COPY modules/01-python-tooling/lab /src/modules/01-python-tooling/lab
COPY modules/03-data-scripts/lab /src/modules/03-data-scripts/lab
COPY modules/10-first-microservice/lab/pyproject.toml modules/10-first-microservice/lab/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --no-install-project

# Then our own code: changing it rebuilds only this small layer.
COPY modules/10-first-microservice/lab/README.md ./
COPY modules/10-first-microservice/lab/src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

# ── Stage 2: the runtime image — no uv, no build tools, no source tree ─────────
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir /data && chown app /data
COPY --from=build /app/.venv /app/.venv
COPY scenarios/acme_crm /app/scenarios/acme_crm

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CRM_API_HOST=0.0.0.0 \
    CRM_API_PORT=8100 \
    CRM_API_DB_PATH=/data/crm.db \
    CRM_API_SCENARIO_DIR=/app/scenarios/acme_crm

USER app
EXPOSE 8100
VOLUME /data
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/healthz', timeout=2)"]
CMD ["crm-api", "serve"]
