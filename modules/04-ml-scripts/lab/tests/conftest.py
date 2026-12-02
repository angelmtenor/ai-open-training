from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl
import pytest

from crm_churn.config import Settings
from crm_churn.features import NUMERIC


def fake_gold(n: int, snapshot: date, seed: int) -> pl.DataFrame:
    """Gold-like rows where low usage and many tickets really do cause churn."""
    rng = np.random.default_rng(seed)
    active = rng.uniform(0.05, 1.0, n)
    tickets = rng.poisson(3, n)
    risk = 2.5 - 6 * active + 0.3 * tickets + rng.normal(0, 0.8, n)
    churned = (risk > np.quantile(risk, 0.8)).astype(int)
    data = {c: rng.uniform(0, 10, n) for c in NUMERIC}
    data |= {"active_ratio_3m": active, "tickets_3m": tickets.astype(float)}
    frame = pl.DataFrame(data).with_columns(
        pl.lit(snapshot).alias("snapshot"),
        pl.Series("customer_id", [f"C{seed}{i:03d}" for i in range(n)]),
        pl.Series("name", [f"Co {i}" for i in range(n)]),
        pl.Series("plan", rng.choice(["starter", "business", "enterprise"], n).tolist()),
        pl.Series("churned_next_6m", churned),
    )
    every_7th = pl.int_range(n) % 7 == 0
    return frame.with_columns(pl.when(every_7th).then(None).otherwise(pl.col("last_nps")).alias("last_nps"))


@pytest.fixture
def settings(tmp_path) -> Settings:
    gold = pl.concat([fake_gold(300, date(2025, 12, 31), 1), fake_gold(300, date(2026, 6, 30), 2)])
    (tmp_path / "gold").mkdir()
    gold.write_parquet(tmp_path / "gold" / "customer_360.parquet")
    raw = tmp_path / "raw"
    raw.mkdir()
    subs = gold.select("customer_id", "churned_next_6m").unique("customer_id")
    subs.with_columns(
        pl.when(pl.col("churned_next_6m") == 1).then(pl.lit("price")).otherwise(pl.lit("")).alias("cancellation_reason")
    ).drop("churned_next_6m").write_csv(raw / "subscriptions.csv")
    return Settings(
        gold_path=tmp_path / "gold" / "customer_360.parquet",
        raw_dir=raw,
        output_dir=tmp_path / "out",
        train_snapshots=[date(2025, 12, 31)],
        n_trials=3,  # tuning works the same with 3 trials; 40 would only slow the tests down
    )
