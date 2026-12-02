"""Customer health score — the business logic, kept free of I/O so it is easy to test.

This is a transparent rule-based score. In module 04 a trained churn model replaces it, and this
function becomes the *baseline* the model has to beat.
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from acme_crm.models import Customer

logger = logging.getLogger(__name__)

# Each factor contributes 0..weight points. Weights sum to 100.
WEIGHTS = {"usage": 40, "recency": 25, "support": 20, "sentiment": 15}


def health_score(customer: Customer) -> int:
    """Return a 0-100 health score (higher is healthier).

    Args:
        customer: A validated customer.

    Returns:
        The rounded score.
    """
    usage = customer.monthly_active_ratio
    recency = max(0.0, 1 - customer.days_since_last_login / 60)  # 0 after two months away
    support = max(0.0, 1 - customer.support_tickets_90d / 15)  # 0 at 15+ tickets in 90 days
    sentiment = customer.nps / 10 if customer.nps is not None else 0.5  # unknown = neutral

    score = (
        WEIGHTS["usage"] * usage
        + WEIGHTS["recency"] * recency
        + WEIGHTS["support"] * support
        + WEIGHTS["sentiment"] * sentiment
    )
    return round(score)


def risk_band(score: int) -> str:
    """Map a health score to a risk band: "high" (< 40), "medium" (40-69) or "low" (>= 70).

    Exercise (module 01, step 6): this function is not implemented yet. Remove the `skip` marker
    in tests/test_exercises.py, watch the tests fail, then make them pass.
    """
    raise NotImplementedError("Exercise: implement risk_band() — see module 01, step 6")


def load_customers(path: Path) -> list[Customer]:
    """Read customers from a CSV file, validating every row.

    Raises:
        pydantic.ValidationError: if a row is invalid. Failing loudly beats scoring bad data.
    """
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    customers = [Customer.model_validate({k: (v if v != "" else None) for k, v in row.items()}) for row in rows]
    logger.info("Loaded %d customers from %s", len(customers), path)
    return customers
