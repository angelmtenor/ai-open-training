"""web: server-rendered pages over crm-api and rag. No JavaScript framework, no database of its own.

| Page | Calls | If the call fails |
|---|---|---|
| `/` customer list | crm-api `GET /customers` | an error page (nothing to show without it) |
| `/customers/{id}` | crm-api insight and tasks | an error page |
| knowledge-base box | rag `POST /ask` | the box is hidden (module 09's fallback) |
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, Form, Request
from fastapi import Path as PathParam
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from servicekit import (
    CallFailed,
    CircuitBreaker,
    RequestIdMiddleware,
    ServiceClient,
    TokenAuthMiddleware,
    TokenVerifier,
)
from servicekit.auth import forward_token

from crm_web import __version__
from crm_web.config import Settings, get_settings

logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
CustomerId = Annotated[str, PathParam(pattern=r"^C\d{3,}$")]


def create_app(
    settings: Settings | None = None, crm: ServiceClient | None = None, rag: ServiceClient | None = None
) -> FastAPI:
    """Build the web app. Tests pass clients on fake transports."""
    settings = settings or get_settings()
    # The user's token goes to crm-api (it decides what they may see), and to no other service.
    crm = crm or ServiceClient(
        "crm-api", settings.crm_api_url, settings.crm_api_timeout, caller="web", auth=forward_token
    )
    rag = rag or ServiceClient(
        "rag", settings.rag_url, settings.rag_timeout, retries=0, caller="web", breaker=CircuitBreaker(2, 30)
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        yield
        crm.close()
        rag.close()

    app = FastAPI(title="web", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None)
    if settings.auth_issuer:  # module 15: no page without a signed-in user
        verifier = TokenVerifier(settings.auth_issuer, settings.auth_audience, settings.auth_jwks_url)
        app.add_middleware(TokenAuthMiddleware, verifier=verifier, header="x-forwarded-access-token")
    app.add_middleware(RequestIdMiddleware)

    def page(request: Request, name: str, code: int = 200, **context: Any) -> HTMLResponse:  # noqa: ANN401
        context = {"sign_out_url": settings.sign_out_url, **context}
        return templates.TemplateResponse(request, name, context, status_code=code)

    def failed(request: Request, err: CallFailed) -> HTMLResponse:
        logger.warning("page failed: %s", err)
        status = 404 if err.status == 404 else 503
        return page(request, "error.html", status, message=str(err), status=status)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        """Liveness: the process answers."""
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def customers(request: Request, q: str = "") -> HTMLResponse:
        """Every customer, filtered by name."""
        try:
            rows = crm.get("/customers?limit=500")
        except CallFailed as err:
            return failed(request, err)
        if q:
            rows = [r for r in rows if q.lower() in r["name"].lower()]
        return page(request, "customers.html", customers=rows, q=q)

    @app.get("/customers/{customer_id}", response_class=HTMLResponse)
    def customer(request: Request, customer_id: CustomerId, question: str = "") -> HTMLResponse:
        """One account: risk, reasons, the written summary, tasks, and the knowledge base."""
        try:
            insight = crm.get(f"/customers/{customer_id}/insight")
            tasks = crm.get(f"/tasks?customer_id={customer_id}")
        except CallFailed as err:
            return failed(request, err)
        kb: dict[str, Any] | None = {"answer": None, "sources": []}
        if question:
            try:
                kb = rag.post("/ask", {"scenario": "acme_crm", "question": question}, idempotent=False)
            except CallFailed as err:
                logger.warning("knowledge base hidden: %s", err)
                kb = None
        elif not rag.breaker.allow():
            kb = None  # rag failed recently: do not offer a box that will not answer
        return page(request, "customer.html", insight=insight, tasks=tasks, kb=kb, question=question)

    @app.post("/customers/{customer_id}/tasks", response_model=None)
    def add_task(
        request: Request,
        customer_id: CustomerId,
        title: Annotated[str, Form(min_length=3, max_length=200)],
        due_date: Annotated[date | None, Form()] = None,
    ) -> RedirectResponse | HTMLResponse:
        """Create a follow-up task, then go back to the customer page (post/redirect/get)."""
        due = due_date or date.today() + timedelta(days=7)
        body = {"customer_id": customer_id, "title": title, "due_date": due.isoformat()}
        try:
            crm.post("/tasks", body, idempotent=False)
        except CallFailed as err:
            return failed(request, err)
        return RedirectResponse(f"/customers/{customer_id}", status_code=303)

    return app
