"""Train on past snapshots, tune LightGBM by cross-validation, compare everything once on the test snapshot.

The split is by *time*, not random: we train on the past (2025) and test on a later period (the
second half of 2026), exactly as the model will be used.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import polars as pl

from crm_churn import models
from crm_churn.config import Settings
from crm_churn.explain import global_importance, plot_beeswarm
from crm_churn.features import LABEL, FeatureBuilder, add_leaky_column
from crm_churn.metrics import evaluate
from crm_churn.report import write_reports

logger = logging.getLogger(__name__)
DEFAULT, TUNED, RULE = "LightGBM (default)", "LightGBM (tuned)", "rule (module 01)"


@dataclass
class TrainResult:
    """Everything a report or a test needs."""

    metrics: dict[str, dict[str, float]]
    cv: dict[str, float]
    params: dict[str, Any]
    k: int
    model_path: Path


def load_split(settings: Settings, leaky: bool = False) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Read the gold table and split it by snapshot date."""
    gold = pl.read_parquet(settings.gold_path)
    if leaky:
        subs = pl.read_csv(settings.raw_dir / "subscriptions.csv", infer_schema=False)
        gold = add_leaky_column(gold, subs)
    train = gold.filter(pl.col("snapshot").is_in(settings.train_snapshots))
    test = gold.filter(pl.col("snapshot") == settings.test_snapshot)
    if train.is_empty() or test.is_empty():
        raise ValueError(f"no rows for {settings.train_snapshots} / {settings.test_snapshot}: run `make data`")
    return train, test


def train(settings: Settings, leaky: bool = False) -> TrainResult:
    """Tune, fit, evaluate, explain; save the model bundle and the reports."""
    train_df, test_df = load_split(settings, leaky)
    fb = FeatureBuilder(leaky=leaky).fit(train_df)
    x_train, x_test = fb.transform(train_df), fb.transform(test_df)
    y_train, y_test = train_df[LABEL].to_numpy(), test_df[LABEL].to_numpy()
    groups = train_df["customer_id"].to_numpy()
    k = math.ceil(settings.top_k_share * len(y_test))
    logger.info(
        "train: %d rows from %d snapshots (%.1f%% churn) · test: %d customers (%.1f%% churn) · k=%d",
        len(y_train),
        train_df["snapshot"].n_unique(),
        100 * y_train.mean(),
        len(y_test),
        100 * y_test.mean(),
        k,
    )

    # 1. Tune on the training snapshots only (grouped cross-validation). Test stays untouched.
    study = models.tune(x_train, y_train, groups, settings.n_trials, settings.seed)
    params = study.best_params
    cv = {DEFAULT: models.cv_pr_auc(x_train, y_train, groups, None, settings.seed), TUNED: study.best_value}
    logger.info("cross-validated PR-AUC on train: %s", ", ".join(f"{n} {v:.3f}" for n, v in cv.items()))

    # 2. Fit on all training rows, then evaluate ONCE on the test snapshot.
    fitted = {
        DEFAULT: models.lightgbm(x_train, y_train, None, settings.seed),
        TUNED: models.lightgbm(x_train, y_train, params, settings.seed),
    }
    scores = {
        "base rate": models.base_rate(y_train, len(y_test)),
        RULE: models.rule_score(test_df),
        **{name: models.predict_risk(m, x_test) for name, m in fitted.items()},
    }
    metrics = {name: evaluate(y_test, s, k) for name, s in scores.items()}
    for name, m in fitted.items():  # the same models on the data they learned from: the overfitting check
        metrics[f"{name} on train"] = evaluate(y_train, models.predict_risk(m, x_train), k)
    for name, m in metrics.items():
        line = f"PR-AUC {m['pr_auc']:.3f}  ROC-AUC {m['roc_auc']:.3f}  precision@{k} {m[f'precision@{k}']:.2f}"
        logger.info("%-28s %s", name, line)
    model = fitted[TUNED]

    # 3. Explain, report, save.
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    importance = global_importance(model, x_test, fb.names)
    plot_beeswarm(model, x_test, fb.names, settings.output_dir / "shap_beeswarm.png")
    predictions = (
        test_df.select("customer_id", "name", "plan", "mrr_eur", LABEL)
        .with_columns(pl.Series("risk", scores[TUNED]), pl.Series("risk_rule", scores[RULE]))
        .sort("risk", descending=True)
    )
    predictions.write_csv(settings.output_dir / "predictions_test.csv")
    write_reports(settings, metrics, scores, y_test, importance, k, leaky, cv, params, len(y_train))

    threshold = float(np.sort(scores[TUNED])[::-1][k - 1])
    bundle = {
        "model": model,
        "features": fb,
        "threshold": threshold,
        "params": params,
        "metrics": metrics,
        "k": k,
        "leaky": leaky,
        "cv": cv,
        "trained_on": [str(d) for d in settings.train_snapshots],
    }
    joblib.dump(bundle, settings.model_path)
    logger.info("model → %s", settings.model_path)
    return TrainResult(metrics, cv, params, k, settings.model_path)
