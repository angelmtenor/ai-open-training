"""The API contract: what goes in and what comes out, as Pydantic models.

FastAPI validates every request against these models, rejects bad input with a 422, and writes
them into the OpenAPI document at /openapi.json. Clients can trust the shapes; so can tests.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

CUSTOMER_ID = r"^C\d{3,}$"
Plan = Literal["starter", "business", "enterprise"]


class CustomerSummary(BaseModel):
    """One row of the customer list."""

    customer_id: str = Field(pattern=CUSTOMER_ID, examples=["C0754"])
    name: str
    plan: Plan
    seats: int
    mrr_eur: float = Field(description="Monthly recurring revenue, in euros")
    account_manager: str


class Customer(CustomerSummary):
    """Everything crm-api knows about one account: the module 03 gold features, without the label."""

    as_of: date = Field(description="The snapshot date the features were computed on")
    industry: str
    country: str
    discount_pct: float
    n_addons: int
    tenure_months: int
    months_to_renewal: int = Field(description="1 = the contract renews next month")
    active_ratio_3m: float | None = Field(description="Share of seats active, last 3 months")
    active_ratio_trend: float | None = Field(description="Change against the 3 months before")
    sessions_per_user_3m: float | None
    features_used_3m: float | None
    tickets_3m: int
    api_calls_3m: int
    last_nps: int | None
    nps_answers: int
    notes_90d: int
    problem_notes_90d: int
    days_since_last_note: int | None


class HealthScore(BaseModel):
    """The rule-based health score from module 01. Module 11 adds the churn model next to it."""

    customer_id: str
    score: int = Field(ge=0, le=100, description="0-100, higher is healthier")
    risk: Literal["high", "medium", "low"]
    method: Literal["rules"] = "rules"
    inputs: dict[str, float | int | None] = Field(description="The values the rules looked at")


class TaskIn(BaseModel):
    """A follow-up task to create."""

    customer_id: str = Field(pattern=CUSTOMER_ID, examples=["C0754"])
    title: str = Field(min_length=3, max_length=200, examples=["Call to discuss the renewal"])
    due_date: date


class Task(TaskIn):
    """A stored follow-up task."""

    id: int
    created_at: datetime


class Readiness(BaseModel):
    """The answer of /readyz."""

    status: Literal["ready", "not ready"]
    customers: int
    reason: str | None = None
