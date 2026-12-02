"""Map a crm-api customer onto the module 01 health score. The scoring rules are not copied: imported.

Module 01's Customer has `days_since_last_login`; the CRM has no logins, so the days since the last
interaction stand in for it. Mapping one model onto another is everyday work at a service boundary.
"""

from __future__ import annotations

from typing import Literal

from acme_crm.health import health_score
from acme_crm.models import Customer as ScoredCustomer

from crm_api.models import Customer, HealthScore


def risk_of(score: int) -> Literal["high", "medium", "low"]:
    """The same bands as module 01's exercise: high below 40, medium below 70, low otherwise."""
    if score < 40:
        return "high"
    return "medium" if score < 70 else "low"


def score_customer(c: Customer) -> HealthScore:
    """Score one customer with the module 01 rules."""
    scored = ScoredCustomer(
        customer_id=c.customer_id,
        name=c.name,
        plan=c.plan,
        seats=c.seats,
        monthly_active_ratio=min(1.0, max(0.0, c.active_ratio_3m or 0.0)),
        support_tickets_90d=c.tickets_3m,
        days_since_last_login=c.days_since_last_note or 0,
        nps=c.last_nps,
    )
    score = health_score(scored)
    inputs = {
        "monthly_active_ratio": round(scored.monthly_active_ratio, 3),
        "support_tickets_90d": scored.support_tickets_90d,
        "days_since_last_contact": scored.days_since_last_login,
        "nps": scored.nps,
    }
    return HealthScore(customer_id=c.customer_id, score=score, risk=risk_of(score), inputs=inputs)
