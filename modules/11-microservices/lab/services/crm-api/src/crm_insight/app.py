"""crm-api v2: module 10's app, imported as it is, plus `GET /customers/{customer_id}/insight`.

Nothing from module 10 is copied. `create_app` builds module 10's app, then adds the two clients,
the request-id middleware and one route.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from string import Template
from typing import Annotated

from crm_api.app import NOT_FOUND, CustomerId, Db, load_customer
from crm_api.app import create_app as create_base_app
from fastapi import FastAPI, Query
from servicekit import CircuitBreaker, RequestIdMiddleware, ServiceClient, TokenAuthMiddleware, TokenVerifier

from crm_insight import __version__
from crm_insight.config import Settings, get_settings
from crm_insight.insight import Insight, build_insight


def create_app(
    settings: Settings | None = None, prediction: ServiceClient | None = None, gateway: ServiceClient | None = None
) -> FastAPI:
    """Build crm-api v2. Tests pass clients that talk to fake transports instead of real services."""
    settings = settings or get_settings()
    app = create_base_app(settings)
    app.version = __version__
    app.summary = "The CRM Copilot's domain service: customers, health scores, tasks and the insight."

    def breaker() -> CircuitBreaker:
        return CircuitBreaker(settings.breaker_threshold, settings.breaker_cooldown)

    prediction = prediction or ServiceClient(
        "prediction",
        settings.prediction_url,
        settings.prediction_timeout,
        retries=settings.prediction_retries,
        caller="crm-api",
        breaker=breaker(),
    )
    gateway = gateway or ServiceClient(
        "llm-gateway", settings.gateway_url, settings.gateway_timeout, retries=1, caller="crm-api", breaker=breaker()
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        yield
        prediction.close()
        gateway.close()

    app.router.lifespan_context = lifespan
    if settings.auth_issuer:  # module 15: every endpoint but the probes and the docs needs a token
        verifier = TokenVerifier(
            settings.auth_issuer, settings.auth_audience, settings.auth_jwks_url, settings.auth_role
        )
        app.add_middleware(TokenAuthMiddleware, verifier=verifier)
    # Outermost: it sets the request id before module 10's logging middleware reads it.
    app.add_middleware(RequestIdMiddleware, access_log=False)
    template = Template((settings.prompts_dir / "insight.md").read_text(encoding="utf-8"))

    @app.get("/customers/{customer_id}/insight", tags=["customers"], responses=NOT_FOUND)
    def get_insight(
        con: Db,
        customer_id: CustomerId,
        summary: Annotated[bool, Query(description="false: risk and reasons only, no LLM call")] = True,
    ) -> Insight:
        """Churn risk, its reasons and a written summary with a draft email. Degrades instead of failing."""
        customer = load_customer(con, customer_id)
        return build_insight(customer, prediction, gateway, template, settings.llm_model, with_summary=summary)

    return app
