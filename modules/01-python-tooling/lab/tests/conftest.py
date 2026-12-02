from __future__ import annotations

from pathlib import Path

import pytest

from acme_crm.models import Customer

LAB_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def sample_csv() -> Path:
    return LAB_DIR / "data" / "sample_customers.csv"


@pytest.fixture
def make_customer():
    """Factory: a healthy customer, with any field overridden."""

    def _make(**overrides) -> Customer:
        base = {
            "customer_id": "C999",
            "name": "Test Co",
            "plan": "business",
            "seats": 10,
            "monthly_active_ratio": 1.0,
            "support_tickets_90d": 0,
            "days_since_last_login": 0,
            "nps": 10,
        }
        return Customer(**(base | overrides))

    return _make
