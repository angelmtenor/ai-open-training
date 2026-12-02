"""Gold: business-ready tables, built with SQL in DuckDB straight from the silver Parquet files.

customer_360 has one row per (snapshot, customer alive at that snapshot). Every feature uses only
data known on or before the snapshot date; the label looks at the 6 months *after* it. That
separation is what makes the table safe to train a model on (module 04).
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import duckdb

logger = logging.getLogger(__name__)

CUSTOMER_360_SQL = """
-- $s is the snapshot date. Features look only at data on or before $s; the label looks after it.
WITH alive AS (
    SELECT sub.*, c.name, c.industry, c.country, c.account_manager
    FROM silver.subscriptions sub
    JOIN silver.customers c USING (customer_id)
    WHERE sub.start_date <= $s AND (sub.end_date IS NULL OR sub.end_date > $s)
),
usage AS (
    SELECT
        customer_id,
        avg(active_users / seats) FILTER (WHERE month > $s - INTERVAL 3 MONTH) AS active_ratio_3m,
        avg(active_users / seats) FILTER (
            WHERE month <= $s - INTERVAL 3 MONTH AND month > $s - INTERVAL 6 MONTH
        ) AS active_ratio_prev_3m,
        avg(sessions / greatest(active_users, 1)) FILTER (WHERE month > $s - INTERVAL 3 MONTH) AS sessions_per_user_3m,
        avg(features_used) FILTER (WHERE month > $s - INTERVAL 3 MONTH) AS features_used_3m,
        sum(tickets_opened) FILTER (WHERE month > $s - INTERVAL 3 MONTH) AS tickets_3m,
        sum(api_calls) FILTER (WHERE month > $s - INTERVAL 3 MONTH) AS api_calls_3m
    FROM silver.monthly_usage
    WHERE month <= $s
    GROUP BY customer_id
),
nps AS (
    SELECT customer_id, arg_max(score, date) AS last_nps, count(*) AS nps_answers
    FROM silver.nps_responses
    WHERE date <= $s
    GROUP BY customer_id
),
notes AS (
    SELECT
        customer_id,
        count(*) FILTER (WHERE date > $s - INTERVAL 90 DAY) AS notes_90d,
        count(*) FILTER (
            WHERE date > $s - INTERVAL 90 DAY AND topic IN ('bug', 'outage', 'support')
        ) AS problem_notes_90d,
        date_diff('day', max(date), $s) AS days_since_last_note
    FROM silver.interactions
    WHERE date <= $s
    GROUP BY customer_id
)
SELECT
    $s AS snapshot,
    a.customer_id, a.name, a.industry, a.country, a.account_manager,
    a.plan, a.seats, a.discount_pct, a.mrr_eur,
    CASE WHEN a.addons IS NULL THEN 0 ELSE len(string_split(a.addons, ';')) END AS n_addons,
    date_diff('month', a.start_date, $s) AS tenure_months,
    -- Contracts renew every 12 months; 1 = renews next month, 12 = just renewed.
    CASE WHEN (11 - date_diff('month', a.start_date, $s) % 12) = 0 THEN 12
         ELSE 11 - date_diff('month', a.start_date, $s) % 12 END AS months_to_renewal,
    u.active_ratio_3m,
    u.active_ratio_3m - u.active_ratio_prev_3m AS active_ratio_trend,
    u.sessions_per_user_3m,
    u.features_used_3m,
    coalesce(u.tickets_3m, 0) AS tickets_3m,
    coalesce(u.api_calls_3m, 0) AS api_calls_3m,
    nps.last_nps,
    coalesce(nps.nps_answers, 0) AS nps_answers,
    coalesce(notes.notes_90d, 0) AS notes_90d,
    coalesce(notes.problem_notes_90d, 0) AS problem_notes_90d,
    notes.days_since_last_note,
    -- Label: churned in the 6 months after the snapshot. Known only later: never a feature.
    CAST(a.end_date IS NOT NULL AND a.end_date <= last_day(($s + INTERVAL 6 MONTH)::DATE) AS INTEGER) AS churned_next_6m
FROM alive a
LEFT JOIN usage u ON u.customer_id = a.customer_id
LEFT JOIN nps ON nps.customer_id = a.customer_id
LEFT JOIN notes ON notes.customer_id = a.customer_id
ORDER BY a.customer_id
"""


def connect(output: Path) -> duckdb.DuckDBPyConnection:
    """An in-memory DuckDB with `silver.*` and `gold.*` views over the Parquet files."""
    con = duckdb.connect()
    for layer in ("silver", "gold"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {layer}")
        for f in sorted((output / layer).glob("*.parquet")):
            con.execute(f"CREATE VIEW {layer}.{f.stem} AS SELECT * FROM read_parquet('{f.as_posix()}')")
    return con


def build_gold(output: Path, snapshots: dict[str, date]) -> Path:
    """Build gold/customer_360.parquet for every snapshot and return its path."""
    gold_dir = output / "gold"
    gold_dir.mkdir(parents=True, exist_ok=True)
    con = connect(output)
    ordered = sorted(snapshots.values())
    con.execute(f"CREATE TABLE customer_360 AS {CUSTOMER_360_SQL}", {"s": ordered[0]})
    for d in ordered[1:]:
        con.execute(f"INSERT INTO customer_360 {CUSTOMER_360_SQL}", {"s": d})
    stats = con.sql(
        "SELECT snapshot, count(*), avg(churned_next_6m) FROM customer_360 GROUP BY snapshot ORDER BY snapshot"
    ).fetchall()
    for snapshot, n, churn in stats:
        logger.info("snapshot %s: %d customers, churn rate %.1f%%", snapshot, n, 100 * churn)
    target = gold_dir / "customer_360.parquet"
    con.execute(f"COPY customer_360 TO '{target.as_posix()}' (FORMAT parquet)")
    return target
