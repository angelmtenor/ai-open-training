"""Turn the gold table into a numeric matrix, the same way at training and at prediction time.

Fit on the training snapshot only (medians, categories), then apply to any other data. Fitting on
the test data, even just for the medians, would leak information about it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import polars as pl

NUMERIC = [
    "seats",
    "discount_pct",
    "mrr_eur",
    "n_addons",
    "tenure_months",
    "months_to_renewal",
    "active_ratio_3m",
    "active_ratio_trend",
    "sessions_per_user_3m",
    "features_used_3m",
    "tickets_3m",
    "api_calls_3m",
    "last_nps",
    "nps_answers",
    "notes_90d",
    "problem_notes_90d",
    "days_since_last_note",
]
CATEGORICAL = {"plan": ["starter", "business", "enterprise"]}
# Domain knowledge turned into a feature: yearly contracts (business, enterprise) mostly end at
# renewal, so "does the renewal fall inside the 6-month window?" matters. Starter is monthly.
ENGINEERED = ["yearly_renewal_in_6m"]
LABEL = "churned_next_6m"
LEAKY = "has_cancellation_reason"  # only known AFTER churn: see `crm-churn train --leaky`


@dataclass
class FeatureBuilder:
    """Learns fill values on training data and builds the feature matrix."""

    leaky: bool = False
    medians: dict[str, float] = field(default_factory=dict)

    @property
    def numeric(self) -> list[str]:
        """Numeric columns used, including the leaky one if requested."""
        return [*NUMERIC, LEAKY] if self.leaky else list(NUMERIC)

    @property
    def names(self) -> list[str]:
        """Feature names, in matrix column order."""
        missing = [f"{c}_missing" for c in ("last_nps", "days_since_last_note")]
        dummies = [f"{col}={v}" for col, values in CATEGORICAL.items() for v in values]
        return [*self.numeric, *missing, *ENGINEERED, *dummies]

    def fit(self, frame: pl.DataFrame) -> FeatureBuilder:
        """Learn the median of each numeric column (on training data only)."""
        self.medians = {
            c: frame.select(pl.col(c).cast(pl.Float64).median().fill_null(0.0)).item() for c in self.numeric
        }
        return self

    def transform(self, frame: pl.DataFrame) -> np.ndarray:
        """Build the matrix: numeric (nulls filled) + missing flags + one-hot categories."""
        if not self.medians:
            raise RuntimeError("call fit() first")
        cols = [frame[c].cast(pl.Float64).fill_null(self.medians[c]).to_numpy() for c in self.numeric]
        cols += [frame[c].is_null().cast(pl.Float64).to_numpy() for c in ("last_nps", "days_since_last_note")]
        yearly = frame["plan"] != "starter"
        cols.append((yearly & (frame["months_to_renewal"] <= 6)).cast(pl.Float64).to_numpy())
        for col, values in CATEGORICAL.items():
            cols += [(frame[col] == v).cast(pl.Float64).to_numpy() for v in values]
        return np.column_stack(cols)


def add_leaky_column(frame: pl.DataFrame, subscriptions: pl.DataFrame) -> pl.DataFrame:
    """Join `cancellation_reason` from today's subscriptions table, as a careless analyst would."""
    reasons = subscriptions.select(
        "customer_id", (pl.col("cancellation_reason").fill_null("") != "").cast(pl.Int8).alias(LEAKY)
    )
    return frame.join(reasons, on="customer_id", how="left")
