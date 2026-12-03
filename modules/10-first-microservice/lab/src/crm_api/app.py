"""crm-api: customers, their health score and follow-up tasks, over HTTP.

`create_app()` builds the app from settings, so tests can point it at their own database.
Every path operation declares its input and output types; FastAPI does the validation, the error
responses and the OpenAPI docs at /docs.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, status
from fastapi.responses import JSONResponse

from crm_api import __version__
from crm_api.config import Settings, get_settings
from crm_api.db import Connection, connect, count_customers
from crm_api.health import score_customer
from crm_api.logs import log_requests
from crm_api.models import CUSTOMER_ID, Customer, CustomerSummary, HealthScore, Readiness, Task, TaskIn

logger = logging.getLogger(__name__)

CustomerId = Annotated[str, Path(pattern=CUSTOMER_ID, examples=["C0754"])]
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No customer with this id"}}


def db(request: Request) -> Iterator[Connection]:
    """One connection per request (a FastAPI dependency), to the database in the app's settings."""
    with connect(request.app.state.settings.db_target) as con:
        yield con


Db = Annotated[Connection, Depends(db)]  # SQLite or Postgres (db.py)


def load_customer(con: Connection, customer_id: str) -> Customer:
    """Read one customer, or answer 404."""
    row = con.execute("SELECT * FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"customer {customer_id} not found")
    return Customer.model_validate(dict(row))


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app for the given settings (default: from the environment)."""
    settings = settings or get_settings()
    app = FastAPI(
        title="crm-api",
        version=__version__,
        summary="The CRM Copilot's domain service: customers, health scores and tasks.",
    )
    app.state.settings = settings
    app.middleware("http")(log_requests)

    # ── Probes: for the runtime, not for people ─────────────────────────────────

    @app.get("/healthz", tags=["probes"])
    def healthz() -> dict[str, str]:
        """Liveness: the process is up and answering. Never touches the database."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["probes"], response_model=Readiness, responses={503: {"model": Readiness}})
    def readyz() -> Readiness | JSONResponse:
        """Readiness: the database is there and seeded, so requests can succeed."""
        n = count_customers(settings.db_target)
        if n == 0:
            body = Readiness(status="not ready", customers=0, reason="no customers — run the seed job")
            return JSONResponse(body.model_dump(), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Readiness(status="ready", customers=n)

    # ── Customers ────────────────────────────────────────────────────────────────

    @app.get("/customers", tags=["customers"])
    def list_customers(con: Db, limit: Annotated[int, Query(ge=1, le=500)] = 100) -> list[CustomerSummary]:
        """Active customers, by id. At most `limit` of them."""
        rows = con.execute("SELECT * FROM customers ORDER BY customer_id LIMIT ?", (limit,)).fetchall()
        return [CustomerSummary.model_validate(dict(r)) for r in rows]

    @app.get("/customers/{customer_id}", tags=["customers"], responses=NOT_FOUND)
    def get_customer(con: Db, customer_id: CustomerId) -> Customer:
        """One customer and its features, as of the latest snapshot."""
        return load_customer(con, customer_id)

    @app.get("/customers/{customer_id}/health", tags=["customers"], responses=NOT_FOUND)
    def get_health(con: Db, customer_id: CustomerId) -> HealthScore:
        """The rule-based health score (module 01) and the inputs behind it."""
        return score_customer(load_customer(con, customer_id))

    # ── Tasks ────────────────────────────────────────────────────────────────────

    @app.get("/tasks", tags=["tasks"])
    def list_tasks(con: Db, customer_id: Annotated[str, Query(pattern=CUSTOMER_ID)]) -> list[Task]:
        """Follow-up tasks of one customer, oldest first."""
        rows = con.execute("SELECT * FROM tasks WHERE customer_id = ? ORDER BY id", (customer_id,)).fetchall()
        return [Task.model_validate(dict(r)) for r in rows]

    @app.post("/tasks", tags=["tasks"], status_code=status.HTTP_201_CREATED, responses=NOT_FOUND)
    def create_task(con: Db, task: TaskIn) -> Task:
        """Create a follow-up task. Not idempotent: sending it twice creates two tasks."""
        load_customer(con, task.customer_id)  # 404 if the customer does not exist
        now = datetime.now(UTC).replace(microsecond=0)
        new_id = con.execute(
            "INSERT INTO tasks (customer_id, title, due_date, created_at) VALUES (?, ?, ?, ?) RETURNING id",
            (task.customer_id, task.title, task.due_date.isoformat(), now.isoformat()),
        ).fetchone()[0]
        logger.info("task %s created for %s", new_id, task.customer_id)
        return Task(id=new_id, created_at=now, **task.model_dump())

    return app
