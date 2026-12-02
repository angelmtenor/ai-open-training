"""Metrics that match the decision: which customers should customer success call this month?

With ~10% churners, accuracy is useless (predicting "nobody churns" is 90% accurate). What matters:
- PR-AUC (average precision): ranking quality focused on the rare positive class.
- precision@k / recall@k: of the k customers we can call, how many will churn, and what share of
  all churners did we reach?
- Brier score: are the probabilities honest (calibration)? Lower is better.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def top_k(scores: np.ndarray, k: int) -> np.ndarray:
    """Indices of the k highest scores (ties broken by position, deterministically)."""
    return np.argsort(-scores, kind="stable")[:k]


def precision_at_k(y: np.ndarray, scores: np.ndarray, k: int) -> float:
    """Share of churners among the k riskiest customers."""
    return float(y[top_k(scores, k)].mean())


def recall_at_k(y: np.ndarray, scores: np.ndarray, k: int) -> float:
    """Share of all churners that are among the k riskiest customers."""
    return float(y[top_k(scores, k)].sum() / max(y.sum(), 1))


def evaluate(y: np.ndarray, scores: np.ndarray, k: int) -> dict[str, float]:
    """All metrics for one model on one dataset."""
    has_both = 0 < y.sum() < len(y)
    return {
        "pr_auc": float(average_precision_score(y, scores)) if has_both else float("nan"),
        "roc_auc": float(roc_auc_score(y, scores)) if has_both else float("nan"),
        "brier": float(brier_score_loss(y, np.clip(scores, 0, 1))),
        f"precision@{k}": precision_at_k(y, scores, k),
        f"recall@{k}": recall_at_k(y, scores, k),
    }
