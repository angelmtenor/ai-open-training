"""Load module 04's model bundle and score one customer with it.

The bundle holds the tuned LightGBM model, the FeatureBuilder fitted on the training data and the
call-list threshold. The service turns one request into the same feature row module 04 used, so
training and serving cannot drift apart: the transformation code is the same import.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
import polars as pl
from pydantic import BaseModel, Field

CUSTOMER_ID = r"^C\d{3,}$"


class CustomerFeatures(BaseModel):
    """What the model needs to know about one customer: module 03's gold features, without the label.

    Extra fields are ignored. A caller can send its whole customer record, and adding a field on its
    side never breaks this service (the "tolerant reader" rule).
    """

    customer_id: str = Field(pattern=CUSTOMER_ID, examples=["C0754"])
    plan: Literal["starter", "business", "enterprise"]
    seats: int
    discount_pct: float
    mrr_eur: float
    n_addons: int
    tenure_months: int
    months_to_renewal: int
    active_ratio_3m: float | None
    active_ratio_trend: float | None
    sessions_per_user_3m: float | None
    features_used_3m: float | None
    tickets_3m: int
    api_calls_3m: int
    last_nps: int | None
    nps_answers: int
    notes_90d: int
    problem_notes_90d: int
    days_since_last_note: int | None


class Reason(BaseModel):
    """One feature that pushed this customer's risk up."""

    feature: str = Field(examples=["active_ratio_3m"])
    value: float = Field(description="The customer's value for the feature")
    impact: float = Field(description="SHAP value: how much it raised the risk, in log-odds")


class Prediction(BaseModel):
    """The model's answer for one customer."""

    customer_id: str
    churn_probability: float = Field(ge=0, le=1, description="Chance of churning in the next 6 months")
    level: Literal["high", "medium", "low"] = Field(
        description="high: on the call list (at or above the threshold); medium: at least half of it; else low"
    )
    threshold: float = Field(description="The call-list threshold chosen in module 04 (top 10% of customers)")
    reasons: list[Reason] = Field(description="Up to three features that raised the risk the most")
    model_version: str = Field(description="First 12 hex digits of the model file's SHA-256")


class ChurnModel:
    """A loaded model bundle. Load once at startup, then score many customers."""

    def __init__(self, path: Path) -> None:
        """Load the bundle written by module 04's training job (only ever load files you created)."""
        bundle = joblib.load(path)
        self.model, self.features, self.threshold = bundle["model"], bundle["features"], float(bundle["threshold"])
        self.version = hashlib.sha256(path.read_bytes()).hexdigest()[:12]

    def predict(self, customer: CustomerFeatures, n_reasons: int = 3) -> Prediction:
        """Probability, level and the top SHAP reasons for one customer."""
        frame = pl.DataFrame([customer.model_dump()])
        x = self.features.transform(frame)
        risk = float(np.asarray(self.model.predict_proba(x))[0, 1])
        # Exact tree SHAP values from LightGBM itself (module 04, explain.py); the last column is the base value.
        contrib = np.asarray(self.model.predict(x, pred_contrib=True))[0, :-1]
        top = [i for i in np.argsort(-contrib)[:n_reasons] if contrib[i] >= 0.001]  # pushes that show up after rounding
        reasons = [
            Reason(feature=self.features.names[i], value=round(float(x[0, i]), 3), impact=round(float(contrib[i]), 3))
            for i in top
        ]
        if risk >= self.threshold:
            level = "high"
        elif risk >= self.threshold / 2:
            level = "medium"
        else:
            level = "low"
        return Prediction(
            customer_id=customer.customer_id,
            churn_probability=round(risk, 4),
            level=level,
            threshold=round(self.threshold, 4),
            reasons=reasons,
            model_version=self.version,
        )
