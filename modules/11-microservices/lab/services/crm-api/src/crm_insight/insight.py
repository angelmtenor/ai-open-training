"""The insight for one account: the churn risk, why, and a written summary with a draft email.

Two calls, two fallbacks (module 09's architecture.yaml):

| Call        | Timeout | When it fails                                         |
|-------------|---------|-------------------------------------------------------|
| prediction  | 2 s     | use the rule-based health score from module 01        |
| llm-gateway | 90 s    | return the risk and its reasons, without the summary  |

The insight is never an error just because a dependency is down: it is *degraded*, and says so.
"""

from __future__ import annotations

import logging
from datetime import date
from string import Template
from typing import Any, Literal

from crm_api.health import score_customer
from crm_api.models import Customer
from pydantic import BaseModel, Field
from servicekit import CallFailed, ServiceClient

logger = logging.getLogger(__name__)


class Risk(BaseModel):
    """How likely the customer is to leave, and what drives it."""

    level: Literal["high", "medium", "low"]
    method: Literal["model", "rules"] = Field(description="model: the churn model; rules: the module 01 fallback")
    churn_probability: float | None = Field(default=None, description="Only from the model")
    health_score: int | None = Field(default=None, description="Only from the rules (0-100, higher is healthier)")
    reasons: list[str] = Field(description="The model's top SHAP features, or the inputs the rules looked at")


class Insight(BaseModel):
    """Everything an account manager needs to act on one account."""

    customer_id: str
    name: str
    as_of: date
    risk: Risk
    summary: str | None = Field(description="Why the account is at risk and a draft email; null without the LLM")
    degraded: list[str] = Field(default=[], description="Each dependency that failed, and what was used instead")


def risk_from_model(p: dict[str, Any]) -> Risk:
    """Map prediction's answer onto our model. Read only the fields we need (tolerant reader)."""
    reasons = [f"{r['feature']} = {r['value']:g} (raises the risk, SHAP {r['impact']:+.2f})" for r in p["reasons"]]
    return Risk(level=p["level"], method="model", churn_probability=p["churn_probability"], reasons=reasons)


def risk_from_rules(customer: Customer) -> Risk:
    """The fallback: module 01's health score, as crm-api already computes it in module 10."""
    health = score_customer(customer)
    reasons = [f"{k} = {v}" for k, v in health.inputs.items()]
    return Risk(level=health.risk, method="rules", health_score=health.score, reasons=reasons)


def insight_prompt(template: Template, customer: Customer, risk: Risk) -> str:
    """Fill prompts/insight.md with the facts the model may use, and nothing else."""
    return template.substitute(
        name=customer.name,
        plan=customer.plan,
        seats=customer.seats,
        mrr=f"{customer.mrr_eur:,.0f}",
        renewal=customer.months_to_renewal,
        level=risk.level,
        method="churn model" if risk.method == "model" else "rule-based health score",
        reasons="\n".join(f"- {r}" for r in risk.reasons),
        account_manager=customer.account_manager,
    )


def build_insight(
    customer: Customer,
    prediction: ServiceClient,
    gateway: ServiceClient,
    template: Template,
    model: str,
    with_summary: bool = True,
) -> Insight:
    """Call prediction, then the LLM gateway. Each failure degrades the insight; none fails it."""
    degraded: list[str] = []
    try:
        risk = risk_from_model(prediction.post("/predict", customer.model_dump(mode="json")))
    except CallFailed as err:
        risk = risk_from_rules(customer)
        degraded.append(f"prediction: {err.reason} — used the rule-based health score")
        logger.warning("prediction failed for %s (%s): fallback to rules", customer.customer_id, err.reason)

    if not with_summary:
        return Insight(
            customer_id=customer.customer_id,
            name=customer.name,
            as_of=customer.as_of,
            risk=risk,
            summary=None,
            degraded=degraded,
        )
    body = {
        "model": model,
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": insight_prompt(template, customer, risk)}],
    }
    try:
        reply = gateway.post("/v1/messages", body, idempotent=False)  # each call costs tokens: no blind retries
        summary: str | None = "".join(b["text"] for b in reply["content"] if b.get("type") == "text").strip()
    except CallFailed as err:
        summary = None
        degraded.append(f"llm-gateway: {err.reason} — no written summary")
        logger.warning("llm-gateway failed for %s (%s): no summary", customer.customer_id, err.reason)

    return Insight(
        customer_id=customer.customer_id,
        name=customer.name,
        as_of=customer.as_of,
        risk=risk,
        summary=summary,
        degraded=degraded,
    )
