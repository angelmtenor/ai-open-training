"""Data contracts: what a valid row of each table looks like.

A contract is the agreement between whoever produces a file and everyone who uses it. Rows that
break it never reach silver: they go to quarantine with the reason, so the problem is visible and
fixable instead of silently corrupting models and dashboards downstream.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CustomerId = Field(pattern=r"^C\d{4}$")


class Row(BaseModel):
    """Base for all contracts: strict about unknown columns, empty strings become None."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _empty_to_none(cls, data: dict) -> dict:
        return {k: (None if v == "" else v) for k, v in data.items()}


class Customer(Row):
    """One customer account."""

    customer_id: str = CustomerId
    name: str = Field(min_length=1)
    industry: str
    country: str
    signup_date: date
    account_manager: str


class Subscription(Row):
    """The current contract of a customer."""

    customer_id: str = CustomerId
    plan: Literal["starter", "business", "enterprise"]
    seats: int = Field(ge=1)
    addons: str | None = None
    discount_pct: int = Field(ge=0, le=20)
    mrr_eur: float = Field(gt=0)
    start_date: date
    end_date: date | None = None
    status: Literal["active", "churned"]
    cancellation_reason: str | None = None

    @model_validator(mode="after")
    def _status_matches_end_date(self) -> Subscription:
        if (self.status == "churned") != (self.end_date is not None):
            raise ValueError("status 'churned' requires an end_date, and 'active' must not have one")
        return self


class MonthlyUsage(Row):
    """Usage of one customer in one month."""

    customer_id: str = CustomerId
    month: date
    seats: int = Field(ge=1)
    active_users: int = Field(ge=0)
    sessions: int = Field(ge=0)
    api_calls: int = Field(ge=0)
    features_used: int = Field(ge=0, le=25)
    tickets_opened: int = Field(ge=0)

    @field_validator("month")
    @classmethod
    def _first_of_month(cls, v: date) -> date:
        if v.day != 1:
            raise ValueError("month must be the first day of a month")
        return v

    @model_validator(mode="after")
    def _active_within_seats(self) -> MonthlyUsage:
        if self.active_users > self.seats:
            raise ValueError("active_users cannot exceed seats")
        return self


class Interaction(Row):
    """A note from an email, call, ticket or meeting."""

    interaction_id: str = Field(pattern=r"^I\d{5}$")
    customer_id: str = CustomerId
    date: date
    channel: Literal["email", "call", "ticket", "meeting"]
    topic: str
    author: str
    text: str = Field(min_length=5)


class NpsResponse(Row):
    """One Net Promoter Score survey answer."""

    customer_id: str = CustomerId
    date: date
    score: int = Field(ge=0, le=10)
    comment: str | None = None


CONTRACTS: dict[str, type[Row]] = {
    "customers": Customer,
    "subscriptions": Subscription,
    "monthly_usage": MonthlyUsage,
    "interactions": Interaction,
    "nps_responses": NpsResponse,
}
