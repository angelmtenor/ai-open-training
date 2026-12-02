"""The seed job: fill crm-db from the module 03 gold layer.

It runs module 03's pipeline (bronze → silver → gold) over the scenario, keeps the latest snapshot
of customer_360 and loads it into SQLite. A job, not an endpoint: it runs once before the service
starts, and again whenever the data changes. Running it twice gives the same result (idempotent).
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb
from crm_data.gold import build_gold
from crm_data.ingest import ingest
from crm_data.scenario import load_scenario

from crm_api.db import SCHEMA, connect

logger = logging.getLogger(__name__)


def seed(scenario_dir: Path, db_path: Path) -> int:
    """Rebuild the customers table from the scenario; keep existing tasks. Returns the customer count."""
    lake = db_path.parent / "lake"
    scenario = load_scenario(scenario_dir)
    ingest(scenario, lake, lake / "inbox")
    # churned_next_6m is the label: what happened *after* the snapshot. A live CRM cannot know it.
    gold = build_gold(lake, scenario.snapshots)

    rel = duckdb.execute(
        "SELECT * EXCLUDE (churned_next_6m) FROM read_parquet($gold) "
        "WHERE snapshot = (SELECT max(snapshot) FROM read_parquet($gold)) ORDER BY customer_id",
        {"gold": gold.as_posix()},
    )
    columns = [c[0] if c[0] != "snapshot" else "as_of" for c in rel.description]
    rows = [tuple(str(v) if c == "as_of" else v for c, v in zip(columns, row, strict=True)) for row in rel.fetchall()]

    db_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as con:
        con.execute("DROP TABLE IF EXISTS customers_new")
        con.execute(f"CREATE TABLE customers_new ({', '.join(columns)}, PRIMARY KEY (customer_id))")
        marks = ", ".join("?" * len(columns))
        con.executemany(f"INSERT INTO customers_new VALUES ({marks})", rows)  # noqa: S608
        # Swap in one transaction: readers see the old table or the new one, never half of each.
        con.execute("DROP TABLE IF EXISTS customers")
        con.execute("ALTER TABLE customers_new RENAME TO customers")
        con.executescript(SCHEMA)
    logger.info("seeded %d customers (as of %s) into %s", len(rows), rows[0][0] if rows else "-", db_path)
    return len(rows)
