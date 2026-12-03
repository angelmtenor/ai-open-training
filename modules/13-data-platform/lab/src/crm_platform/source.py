"""The CRM, simulated: every night it drops a full extract of its five tables in the landing zone.

The scenario's data ends on 2026-06-30, the last quarter close. In July, each nightly extract
brings late data for that quarter: a few customers' June usage is corrected (fewer active users,
more tickets) and their late NPS answers arrive. The changes add up day after day, and they are
the same every time for the same date, so the lab is reproducible.

`bad=True` simulates a bug in the CRM's usage export: June's active users are replaced by the
number of sessions, which is far above the number of seats. The contracts catch every such row.
"""

from __future__ import annotations

import csv
import io
import logging
import random
from datetime import date, timedelta

from crm_data.scenario import load_scenario

from crm_platform.config import Settings
from crm_platform.lake import Lake

logger = logging.getLogger(__name__)

LAST_MONTH = "2026-06-01"  # the month the late data belongs to
QUARTER_CLOSE = "2026-06-30"
CHANGES_PER_DAY = 12


def first_day(settings: Settings) -> date:
    """The first extract: the day after the scenario's last snapshot."""
    return max(load_scenario(settings.scenario_dir).snapshots.values()) + timedelta(days=1)


def read_tables(settings: Settings) -> dict[str, list[dict[str, str]]]:
    """The scenario's raw tables, as rows of strings (exactly what a CSV export holds)."""
    scenario = load_scenario(settings.scenario_dir)
    tables = {}
    for table, file in scenario.tables.items():
        with (scenario.raw_dir / file).open(newline="", encoding="utf-8") as f:
            tables[table] = list(csv.DictReader(f))
    return tables


def late_data(tables: dict[str, list[dict[str, str]]], day: date) -> list[str]:
    """Apply one day's late data in place; return the customers it touched."""
    rng = random.Random(day.toordinal())  # noqa: S311 - a simulation: same date, same changes
    alive = {s["customer_id"] for s in tables["subscriptions"] if not s["end_date"] or s["end_date"] > QUARTER_CLOSE}
    usage = tables["monthly_usage"]
    june = {r["customer_id"]: r for r in usage if r["month"] == LAST_MONTH and r["customer_id"] in alive}
    touched = rng.sample(sorted(june), CHANGES_PER_DAY)
    for cid in touched:
        row = june[cid]
        row["active_users"] = str(int(int(row["active_users"]) * 0.6))
        row["tickets_opened"] = str(int(row["tickets_opened"]) + 3)
        score = rng.randint(2, 6)
        tables["nps_responses"].append(
            {"customer_id": cid, "date": QUARTER_CLOSE, "score": str(score), "comment": "late survey answer"}
        )
    return touched


def build_extract(settings: Settings, day: date, bad: bool = False) -> dict[str, list[dict[str, str]]]:
    """The full extract for a day: the scenario plus every late change from the first day to this one."""
    tables = read_tables(settings)
    d = first_day(settings) + timedelta(days=1)
    while d <= day:
        late_data(tables, d)
        d += timedelta(days=1)
    if bad:
        for row in tables["monthly_usage"]:
            if row["month"] == LAST_MONTH:
                row["active_users"] = row["sessions"]
    return tables


def to_csv(rows: list[dict[str, str]]) -> bytes:
    """Rows -> CSV bytes, header first."""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def export(settings: Settings, lake: Lake, day: date, bad: bool = False) -> list[str]:
    """Drop the day's extract in landing/<day>/; return the keys written."""
    keys = []
    for table, rows in build_extract(settings, day, bad).items():
        key = f"landing/{day.isoformat()}/{table}.csv"
        lake.put_bytes(key, to_csv(rows))
        keys.append(key)
    logger.info(
        "CRM export %s%s: %d tables → landing/%s/", day, " (with a broken usage file)" if bad else "", len(keys), day
    )
    return keys
