# 10 — Your first microservice

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** wrap the CRM library in a real web service: typed contracts, tests, health checks and a hardened container image.
>
> **Level 2 (Services and architecture) · Rung 2 (local microservices) · ~3 h · Skills Map 2.1, 2.4**

## Why this matters

A service lets any client use your logic: a web app, another service, an agent. FastAPI gives you validation and documentation for free. The container gives you the same runtime on your laptop, in CI and in production.

## Concepts

- HTTP and REST basics: resources, methods, status codes, idempotency
- FastAPI: path operations, Pydantic request/response models, dependency injection, OpenAPI docs
- Health vs readiness endpoints
- Testing with `TestClient`; contract tests on the OpenAPI schema
- Dockerfile best practices: multi-stage, pinned base, uv cache, non-root user, small image
- Configuration via environment variables, the same `Settings` class as module 01

## Lab plan

1. `crm-api`: `GET /customers`, `GET /customers/{id}`, `GET /customers/{id}/health`, reusing the module 01 package
2. Tests for every endpoint, including 404 and validation errors
3. `/healthz` and `/readyz`; structured JSON logs per request
4. A multi-stage, non-root Dockerfile; `make docker-build docker-run`
5. Explore the generated docs at `/docs` and call the API with `curl` and `httpie`

## Challenges

1. Add pagination and filtering by plan
2. Add `POST /customers` with validation
3. Shrink the image and measure the size difference

## Done when…

- [ ] `make check` and `make docker-run` both work
- [ ] The OpenAPI docs describe every endpoint
- [ ] The container runs as a non-root user

## Going further

- [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/)
- [Docker build best practices](https://docs.docker.com/build/building/best-practices/)
