from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from crm_data.gold import build_gold, connect
from crm_data.ingest import ingest
from crm_data.quality import write_report

LAB = Path(__file__).resolve().parents[1]


def test_ingest_writes_bronze_silver_and_manifest(mini_scenario, tmp_path):
    out = tmp_path / "out"
    results = ingest(mini_scenario, out, tmp_path / "no-inbox")
    assert {r.table for r in results} == set(mini_scenario.tables)
    assert all(r.rows_quarantined == 0 for r in results)
    manifest = json.loads((out / "bronze" / "_manifest.json").read_text())
    assert len(manifest) == 5
    assert len(manifest[0]["sha256"]) == 64
    assert pl.read_parquet(out / "silver" / "monthly_usage.parquet")["month"].dtype == pl.Date


def test_inbox_batch_with_bad_rows_goes_to_quarantine(mini_scenario, tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    shutil.copy(LAB / "inbox_samples" / "monthly_usage__2027-01.csv", inbox)
    results = ingest(mini_scenario, tmp_path / "out", inbox)
    usage = next(r for r in results if r.table == "monthly_usage")
    assert usage.rows_quarantined == 5  # see inbox_samples: 2 good rows, 5 broken ones
    quarantined = pl.read_csv(tmp_path / "out" / "quarantine" / "monthly_usage.csv", infer_schema=False)
    assert "_error" in quarantined.columns


def test_gold_features_only_use_the_past(mini_scenario, tmp_path):
    out = tmp_path / "out"
    ingest(mini_scenario, out, tmp_path / "no-inbox")
    gold = pl.read_parquet(build_gold(out, {"train": date(2025, 12, 31)}))
    assert gold.height == 2
    stays = gold.filter(pl.col("customer_id") == "C0001").row(0, named=True)
    leaves = gold.filter(pl.col("customer_id") == "C0002").row(0, named=True)
    # January 2026 had 100% active users, but it is after the snapshot: the feature must ignore it.
    assert stays["active_ratio_3m"] == pytest.approx(0.8)
    assert leaves["active_ratio_3m"] == pytest.approx(0.2)
    assert stays["n_addons"] == 2
    assert stays["last_nps"] == 10
    assert leaves["problem_notes_90d"] == 1
    # Contract years end in December (C0001, signed January) and February (C0002, signed March).
    assert (stays["months_to_renewal"], leaves["months_to_renewal"]) == (12, 2)
    assert (stays["churned_next_6m"], leaves["churned_next_6m"]) == (0, 1)


def test_churned_customer_is_not_in_a_later_snapshot(mini_scenario, tmp_path):
    out = tmp_path / "out"
    ingest(mini_scenario, out, tmp_path / "no-inbox")
    gold = pl.read_parquet(build_gold(out, {"test": date(2026, 6, 30)}))
    assert gold["customer_id"].to_list() == ["C0001"]


def test_sql_views_and_report(mini_scenario, tmp_path):
    out = tmp_path / "out"
    results = ingest(mini_scenario, out, tmp_path / "no-inbox")
    build_gold(out, mini_scenario.snapshots)
    n = connect(out).sql("SELECT count(*) FROM gold.customer_360").fetchall()[0][0]
    assert n == 7  # 2 customers at each of the 3 training snapshots, 1 at the test snapshot (C0002 left)
    report = write_report(out, results).read_text()
    assert "## gold.customer_360" in report
