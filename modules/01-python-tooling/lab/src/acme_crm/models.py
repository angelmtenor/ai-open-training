"""Domain models: what a customer *is*, validated at the boundary."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Plan = Literal["starter", "business", "enterprise"]


class Customer(BaseModel):
    """One Acme Cloud customer account, as exported from the CRM."""

    customer_id: str = Field(pattern=r"^C\d{3,}$")
    name: str = Field(min_length=1)
    plan: Plan
    seats: int = Field(ge=1)
    monthly_active_ratio: float = Field(ge=0, le=1, description="Share of seats active in the last 30 days")
    support_tickets_90d: int = Field(ge=0)
    days_since_last_login: int = Field(ge=0)
    nps: int | None = Field(default=None, ge=0, le=10, description="Last Net Promoter Score answer, if any")
