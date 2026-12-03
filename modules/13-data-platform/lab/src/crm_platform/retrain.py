"""Retrain the churn model from the lake, and register it in MLflow.

The data is the published gold, so every model is trained on data that passed the gate, and the
run in MLflow records which lake run it came from. The new version becomes the `champion` only if
it is at least as good as the current champion on the test snapshot.
"""

from __future__ import annotations

import contextlib
import logging
from typing import Any

import mlflow
from crm_churn.config import Settings as ChurnSettings
from crm_churn.train import TUNED
from crm_churn.train import train as train_model
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from crm_platform.config import Settings
from crm_platform.lake import POINTER, Lake
from crm_platform.pipeline import GOLD

logger = logging.getLogger(__name__)

CHAMPION = "champion"


def champion_pr_auc(client: MlflowClient, name: str) -> float | None:
    """The test PR-AUC of the current champion, or None if there is none."""
    try:
        version = client.get_model_version_by_alias(name, CHAMPION)
    except MlflowException:
        return None
    return client.get_run(version.run_id).data.metrics.get("pr_auc") if version.run_id else None


def retrain(settings: Settings, lake: Lake, trials: int | None = None) -> dict[str, Any]:
    """Train on the published gold, log the run, register a version, promote it if it is better."""
    pointer = lake.get_json(POINTER)
    if not pointer:
        raise RuntimeError("nothing published yet: land and run a day first")
    work = settings.work_dir / "retrain"
    gold = lake.download(pointer["gold"], work / GOLD)
    churn = ChurnSettings(gold_path=gold, raw_dir=work, output_dir=work / "model", n_trials=trials or settings.trials)
    result = train_model(churn)
    tuned = result.metrics[TUNED]

    mlflow.set_tracking_uri(settings.mlflow_url)
    mlflow.set_experiment("churn")
    with mlflow.start_run(run_name=f"retrain on {pointer['run']}") as run:
        mlflow.set_tags({"data.run": pointer["run"], "data.gold": pointer["gold"]})
        mlflow.log_params({"n_trials": churn.n_trials, **result.params})
        mlflow.log_metrics({"pr_auc": tuned["pr_auc"], "roc_auc": tuned["roc_auc"], "cv_pr_auc": result.cv[TUNED]})
        mlflow.log_artifact(str(result.model_path), artifact_path="model")
        source = mlflow.get_artifact_uri("model")

    client = MlflowClient()
    with contextlib.suppress(MlflowException):  # it already exists
        client.create_registered_model(settings.model_name)
    best = champion_pr_auc(client, settings.model_name)
    version = client.create_model_version(settings.model_name, source=source, run_id=run.info.run_id)
    promoted = best is None or tuned["pr_auc"] >= best
    if promoted:
        client.set_registered_model_alias(settings.model_name, CHAMPION, version.version)
    logger.info(
        "%s version %s: PR-AUC %.3f (champion %s) → %s",
        settings.model_name,
        version.version,
        tuned["pr_auc"],
        "none" if best is None else f"{best:.3f}",
        "promoted to champion" if promoted else "kept as a challenger",
    )
    return {"version": str(version.version), "pr_auc": tuned["pr_auc"], "champion_before": best, "promoted": promoted,
            "data_run": pointer["run"]}  # fmt: skip
