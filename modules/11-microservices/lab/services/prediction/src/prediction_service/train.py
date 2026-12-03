"""The training job: fresh gold data with module 03's pipeline, then module 04's training.

A job, not an endpoint: it runs, writes a new model bundle into the models store, and exits.
The service loads the bundle when it (re)starts.
"""

from __future__ import annotations

import json
import logging

import polars as pl
from crm_churn.config import Settings as ChurnSettings
from crm_churn.train import train as train_model
from crm_data.gold import build_gold
from crm_data.ingest import ingest
from crm_data.scenario import load_scenario

from prediction_service.config import Settings
from prediction_service.drift import reference

logger = logging.getLogger(__name__)


def train(settings: Settings, trials: int) -> None:
    """Build gold from the scenario, then tune, evaluate and save the model."""
    scenario = load_scenario(settings.scenario_dir)
    ingest(scenario, settings.lake_dir, settings.lake_dir / "inbox")
    gold = build_gold(settings.lake_dir, scenario.snapshots)
    churn = ChurnSettings(
        gold_path=gold,
        raw_dir=settings.scenario_dir / "data" / "raw",
        output_dir=settings.model_dir,
        n_trials=trials,
    )
    train_model(churn)
    # What "normal" looks like for drift monitoring: the rows the model learned from.
    rows = pl.read_parquet(gold).filter(pl.col("snapshot").is_in(churn.train_snapshots))
    settings.reference_path.write_text(json.dumps(reference(rows), indent=2), encoding="utf-8")
    logger.info("drift reference → %s", settings.reference_path)
