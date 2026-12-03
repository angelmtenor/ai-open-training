"""The seed job: fill crm-db from the module 03 gold layer.

It runs module 03's pipeline (bronze → silver → gold) over the scenario, keeps the latest snapshot
of customer_360 and loads it into SQLite. A job, not an endpoint: it runs once before the service
starts, and again whenever the data changes. Running it twice gives the same result (idempotent).
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import duckdb
from crm_data.gold import build_gold
from crm_data.ingest import ingest
from crm_data.scenario import load_scenario

from crm_api.db import Target, connect, is_postgres, tasks_schema

logger = logging.getLogger(__name__)


def sql_type(duckdb_type: object) -> str:
    """A column type both SQLite and Postgres understand."""
    name = str(duckdb_type).upper()
    if name in {"BIGINT", "INTEGER", "SMALLINT", "TINYINT", "HUGEINT", "UBIGINT", "UINTEGER"}:
        return "BIGINT"
    if name in {"DOUBLE", "FLOAT", "REAL"} or name.startswith("DECIMAL"):
        return "DOUBLE PRECISION"
    if name == "BOOLEAN":
        return "BOOLEAN"
    return "TEXT"


def seed(scenario_dir: Path, db: Target) -> int:
    """Rebuild the customers table from the scenario; keep existing tasks. Returns the customer count.

    `db` is a SQLite file or a postgresql:// URL (module 12).
    """
    with tempfile.TemporaryDirectory() as scratch:
        lake = Path(scratch) if is_postgres(db) else Path(db).parent / "lake"
        return _seed(scenario_dir, db, lake)


def _seed(scenario_dir: Path, db: Target, lake: Path) -> int:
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
    types = ["TEXT" if c == "as_of" else sql_type(d[1]) for c, d in zip(columns, rel.description, strict=True)]
    rows = [tuple(str(v) if c == "as_of" else v for c, v in zip(columns, row, strict=True)) for row in rel.fetchall()]

    if not is_postgres(db):
        Path(db).parent.mkdir(parents=True, exist_ok=True)
    with connect(db) as con:
        con.execute("DROP TABLE IF EXISTS customers_new")
        con.execute(
            f"CREATE TABLE customers_new ({', '.join(f'{c} {t}' for c, t in zip(columns, types, strict=True))})"
        )
        marks = ", ".join("?" * len(columns))
        con.executemany(f"INSERT INTO customers_new VALUES ({marks})", rows)  # noqa: S608
        # Swap in one transaction: readers see the old table or the new one, never half of each.
        con.execute("DROP TABLE IF EXISTS customers")
        con.execute("ALTER TABLE customers_new RENAME TO customers")
        con.execute("CREATE UNIQUE INDEX customers_by_id ON customers (customer_id)")
        con.execute(tasks_schema(db))
    where = "Postgres" if is_postgres(db) else db  # never log a URL: it may hold a password
    logger.info("seeded %d customers (as of %s) into %s", len(rows), rows[0][0] if rows else "-", where)
    return len(rows)
