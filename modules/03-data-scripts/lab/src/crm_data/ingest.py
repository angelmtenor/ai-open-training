"""Bronze and silver.

bronze/      every input file exactly as received, plus a manifest (rows, checksum, time).
silver/      one typed Parquet file per table: only rows that pass the contract.
quarantine/  rows that failed, with the reason, one CSV per table.

New batches for a table can be dropped into the inbox as `<table>__<anything>.csv`; they are
appended to that table on the next run.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import polars as pl
from pydantic import ValidationError

from crm_data.contracts import CONTRACTS
from crm_data.scenario import Scenario

logger = logging.getLogger(__name__)


@dataclass
class TableResult:
    """What happened to one table."""

    table: str
    files: list[str] = field(default_factory=list)
    rows_in: int = 0
    rows_valid: int = 0
    rows_quarantined: int = 0


def input_files(scenario: Scenario, inbox: Path, table: str) -> list[Path]:
    """The raw file of a table plus any inbox batches for it, in a stable order."""
    files = [scenario.raw_dir / scenario.tables[table]]
    if inbox.exists():
        files += sorted(inbox.glob(f"{table}__*.csv"))
    return files


def sha256(path: Path) -> str:
    """Checksum, so we can prove later which exact file was ingested."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_rows(table: str, rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split rows into (valid, quarantined). Valid rows are typed; quarantined rows keep the error."""
    contract = CONTRACTS[table]
    valid, bad = [], []
    for row in rows:
        try:
            valid.append(contract.model_validate(row).model_dump())
        except ValidationError as exc:
            reason = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'row'}: {e['msg']}" for e in exc.errors())
            bad.append({**row, "_error": reason})
    return valid, bad


def ingest(scenario: Scenario, output: Path, inbox: Path) -> list[TableResult]:
    """Land every input file in bronze, validate it, and write silver and quarantine."""
    bronze, silver, quarantine = output / "bronze", output / "silver", output / "quarantine"
    for d in (bronze, silver, quarantine):
        d.mkdir(parents=True, exist_ok=True)
    manifest, results = [], []

    for table in scenario.tables:
        result = TableResult(table)
        rows: list[dict] = []
        for path in input_files(scenario, inbox, table):
            shutil.copy2(path, bronze / path.name)
            with path.open(newline="", encoding="utf-8") as f:
                batch = list(csv.DictReader(f))
            rows += batch
            result.files.append(path.name)
            manifest.append({"table": table, "file": path.name, "rows": len(batch), "sha256": sha256(path)})

        valid, bad = validate_rows(table, rows)
        result.rows_in, result.rows_valid, result.rows_quarantined = len(rows), len(valid), len(bad)
        contract = CONTRACTS[table]
        frame = pl.DataFrame(valid) if valid else pl.DataFrame(schema=list(contract.model_fields))
        frame.write_parquet(silver / f"{table}.parquet")

        qfile = quarantine / f"{table}.csv"
        if bad:
            with qfile.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(bad[0]))
                writer.writeheader()
                writer.writerows(bad)
            logger.warning("%s: %d row(s) quarantined → %s", table, len(bad), qfile)
        elif qfile.exists():
            qfile.unlink()
        logger.info("%s: %d in, %d valid", table, result.rows_in, result.rows_valid)
        results.append(result)

    (bronze / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return results
