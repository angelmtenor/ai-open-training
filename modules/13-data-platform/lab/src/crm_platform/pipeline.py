"""One run of the pipeline for one landed date: land → validate → gate → gold → events → publish.

Compute and storage are separate: the run downloads its inputs from the lake into a scratch
folder, runs module 03's code on them, and uploads what it made. Any machine can run it.

The order of the last three steps is what makes a retry safe:
1. gold is written under runs/<date>/ (nobody reads it yet);
2. the changed customers are sent as events (at least once: a retry may send them again);
3. the pointer moves, and the run is published.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Protocol

import polars as pl
from crm_data.contracts import CONTRACTS
from crm_data.gold import build_gold
from crm_data.ingest import ingest
from crm_data.quality import write_report
from crm_data.scenario import load_scenario

from crm_platform import __version__
from crm_platform.config import Settings
from crm_platform.gate import as_dicts, check_batch
from crm_platform.lake import POINTER, Lake

logger = logging.getLogger(__name__)

GOLD = "gold/customer_360.parquet"
LABEL = "churned_next_6m"  # known only later: never leaves gold, never in an event
NOT_FEATURES = {"snapshot", LABEL}


class Bus(Protocol):
    """Where events go: Kafka in the stack, a list in the tests."""

    def publish(self, key: str, event: dict) -> None:
        """Queue one event."""

    def flush(self) -> None:
        """Wait until every queued event is stored by the broker, or raise."""


def now() -> str:
    """UTC time, ISO format."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def latest(gold: pl.DataFrame) -> pl.DataFrame:
    """The rows of the newest snapshot: the customers as they are today."""
    return gold.filter(pl.col("snapshot") == gold["snapshot"].max())


def changed_customers(new: pl.DataFrame, old: pl.DataFrame | None) -> pl.DataFrame:
    """Rows of the newest snapshot that are new or differ from the previous publish."""
    new = latest(new)
    if old is None:
        return new
    cols = [c for c in new.columns if c not in NOT_FEATURES]
    fingerprint = pl.struct(cols).hash().alias("_fp")
    before = latest(old).select("customer_id", fingerprint)
    return (
        new.with_columns(fingerprint)
        .join(before, on="customer_id", how="left", suffix="_old")
        .filter(pl.col("_fp_old").is_null() | (pl.col("_fp") != pl.col("_fp_old")))
        .drop("_fp", "_fp_old")
    )


def to_event(row: dict, run_id: str) -> dict:
    """A customer.updated event: the features of one customer, without the label."""
    snapshot = row["snapshot"]
    features = {k: v for k, v in row.items() if k not in NOT_FEATURES}
    return {"type": "customer.updated", "customer_id": row["customer_id"], "as_of": str(snapshot), "run": run_id,
            "features": features}  # fmt: skip


def sha256(data: bytes) -> str:
    """Checksum of an input file, for lineage."""
    return hashlib.sha256(data).hexdigest()


def run(settings: Settings, lake: Lake, day: date, bus: Bus) -> dict:
    """Process landing/<day>/ and return the run record (also written to runs/<day>/_run.json)."""
    run_id = day.isoformat()
    record: dict = {"run": run_id, "started": now(), "code": f"crm-platform {__version__}", "inputs": []}
    work = settings.work_dir / run_id
    shutil.rmtree(work, ignore_errors=True)
    raw, out = work / "data" / "raw", work / "lake"

    # 1. Land: copy the day's files from the lake to the scratch folder, with checksums.
    scenario = replace(load_scenario(settings.scenario_dir), root=work)
    landed = set()
    for key in lake.keys(f"landing/{run_id}/"):
        path = lake.download(key, raw / key.rsplit("/", 1)[1])
        data = path.read_bytes()
        record["inputs"].append({"key": key, "rows": data.count(b"\n") - 1, "sha256": sha256(data)})
        landed.add(path.stem)
    for table, file in scenario.tables.items():  # a missing table becomes an empty file: the gate reports it
        if not (raw / file).exists():
            (raw / file).write_text(",".join(CONTRACTS[table].model_fields) + "\n", encoding="utf-8")

    # 2. Validate against the contracts (module 03): silver and quarantine.
    results = ingest(scenario, out, work / "inbox")
    customers = pl.read_parquet(out / "silver" / "customers.parquet").height
    previous = lake.get_json(POINTER)
    checks = check_batch(
        settings, results, landed, set(scenario.tables), customers, previous and previous.get("customers")
    )
    report = write_report(out, results)
    record["outputs"] = lake.upload_dir(f"runs/{run_id}/silver", out / "silver")
    record["outputs"] += lake.upload_dir(f"runs/{run_id}/quarantine", out / "quarantine")
    lake.put_file(f"runs/{run_id}/quality_report.md", report)
    record["checks"] = as_dicts(checks)

    # 3. The gate.
    failed = [c for c in checks if not c.ok]
    if failed:
        record |= {"status": "blocked", "finished": now()}
        lake.put_json(f"runs/{run_id}/_run.json", record)
        for c in failed:
            logger.error("ALERT run %s blocked by the quality gate: %s (%s)", run_id, c.name, c.detail)
        logger.error("ALERT nothing published; gold still points to run %s", previous and previous["run"])
        return record

    # 4. Gold (module 03), next to the run's silver.
    gold_path = build_gold(out, scenario.snapshots)
    lake.put_file(f"runs/{run_id}/{GOLD}", gold_path)
    record["outputs"].append(f"runs/{run_id}/{GOLD}")

    # 5. Events for the customers whose features changed since the last publish.
    old = None
    if previous:
        old = pl.read_parquet(lake.download(f"runs/{previous['run']}/{GOLD}", work / "previous.parquet"))
    changes = changed_customers(pl.read_parquet(gold_path), old)
    for row in changes.iter_rows(named=True):
        bus.publish(row["customer_id"], to_event(row, run_id))
    bus.flush()

    # 6. Publish: write the run record, then move the pointer.
    record |= {"status": "published", "finished": now(), "customers": customers, "events": changes.height}
    lake.put_json(f"runs/{run_id}/_run.json", record)
    lake.put_json(POINTER, {"run": run_id, "gold": f"runs/{run_id}/{GOLD}", "customers": customers,
                            "published": record["finished"]})  # fmt: skip
    logger.info("run %s published: %d customers, %d changed → %d event(s)", run_id, customers, *[changes.height] * 2)
    shutil.rmtree(work, ignore_errors=True)
    return record
