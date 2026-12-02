"""The candidates, from dumbest to smartest. A model only earns its complexity if it beats the simpler ones.

1. Base rate: everyone gets the average churn rate (ranks nobody).
2. Rule: the transparent health score from module 01.
3. LightGBM with default parameters: powerful, but tends to memorise small datasets.
4. LightGBM tuned with Optuna: parameters chosen by cross-validation on the training data only.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import optuna
import polars as pl
from lightgbm import LGBMClassifier
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedGroupKFold

logger = logging.getLogger(__name__)

# n_jobs: LightGBM uses every CPU thread by default. On small data the threads spend more time
# coordinating than computing (on a 16-thread laptop: 50 s instead of 0.1 s per model). Pin it.
FIXED: dict[str, Any] = {"n_jobs": 4, "verbose": -1, "subsample_freq": 1}


def base_rate(y_train: np.ndarray, n: int) -> np.ndarray:
    """Baseline 1: everyone gets the training churn rate. It ranks nobody above anybody."""
    return np.full(n, y_train.mean())


def rule_score(frame: pl.DataFrame) -> np.ndarray:
    """Baseline 2: the transparent health rule from module 01, turned into a risk (1 - health)."""
    usage = frame["active_ratio_3m"].fill_null(0.5).to_numpy()
    support = 1 - np.minimum(frame["tickets_3m"].fill_null(0).to_numpy() / 15, 1)
    sentiment = frame["last_nps"].cast(pl.Float64).fill_null(5).to_numpy() / 10
    health = 0.55 * usage + 0.25 * support + 0.20 * sentiment
    return 1 - health


def lightgbm(x: np.ndarray, y: np.ndarray, params: dict[str, Any] | None = None, seed: int = 42) -> LGBMClassifier:
    """Gradient-boosted trees. Without `params`, LightGBM's defaults (31 leaves, 100 trees)."""
    return LGBMClassifier(**FIXED, **(params or {}), random_state=seed).fit(x, y)


def predict_risk(model: LGBMClassifier, x: np.ndarray) -> np.ndarray:
    """Churn probability per row (the second column of predict_proba)."""
    return np.asarray(model.predict_proba(x))[:, 1]


def search_space(trial: optuna.Trial) -> dict[str, Any]:
    """The parameters worth tuning on small tabular data, with sensible ranges."""
    return {
        "n_estimators": trial.suggest_int("n_estimators", 100, 800, step=50),
        "learning_rate": trial.suggest_float("learning_rate", 0.005, 0.1, log=True),
        "num_leaves": trial.suggest_int("num_leaves", 4, 32),  # tree complexity
        "max_depth": trial.suggest_int("max_depth", 2, 6),
        "min_child_samples": trial.suggest_int("min_child_samples", 10, 150),  # rows per leaf: anti-memorising
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),  # rows per tree
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.4, 1.0),  # features per tree
        "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 50, log=True),  # L2 penalty
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 5, log=True),  # L1 penalty
    }


def cv_pr_auc(
    x: np.ndarray, y: np.ndarray, groups: np.ndarray, params: dict[str, Any] | None = None, seed: int = 42
) -> float:
    """Mean PR-AUC over 5 folds of the TRAINING data. The test snapshot is never touched.

    Folds are grouped by customer: with stacked snapshots the same customer appears several times,
    and it must never be in the fitting part and the validation part at once (that would leak).
    """
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=0)
    scores = []
    for fit_idx, val_idx in folds.split(x, y, groups):
        model = lightgbm(x[fit_idx], y[fit_idx], params, seed)
        scores.append(average_precision_score(y[val_idx], predict_risk(model, x[val_idx])))
    return float(np.mean(scores))


def tune(x: np.ndarray, y: np.ndarray, groups: np.ndarray, n_trials: int, seed: int = 42) -> optuna.Study:
    """Bayesian search (Optuna's TPE): each trial proposes parameters, informed by the trials before it."""
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(lambda t: cv_pr_auc(x, y, groups, search_space(t), seed), n_trials=n_trials)
    logger.info("Optuna: best cross-validated PR-AUC %.3f after %d trials", study.best_value, n_trials)
    return study
