"""Data-quality report: what is in each layer, and what looks wrong. Written as Markdown."""

from __future__ import annotations

from pathlib import Path

import polars as pl

from crm_data.ingest import TableResult


def profile(frame: pl.DataFrame) -> list[str]:
    """One Markdown table row per column: type, nulls, min, max."""
    rows = []
    for name, dtype in frame.schema.items():
        col = frame[name]
        nulls = col.null_count()
        lo = hi = ""
        if dtype.is_numeric() or dtype.is_temporal():
            lo, hi = col.min(), col.max()
        rows.append(f"| `{name}` | {dtype} | {nulls} ({100 * nulls / max(frame.height, 1):.1f}%) | {lo} | {hi} |")
    return rows


def write_report(output: Path, results: list[TableResult] | None = None) -> Path:
    """Write output/quality_report.md and return its path."""
    lines = ["# Data-quality report", ""]
    if results:
        lines += ["## Ingestion", "", "| Table | Files | Rows in | Valid | Quarantined |", "|---|---|---|---|---|"]
        for r in results:
            flag = " ⚠️" if r.rows_quarantined else ""
            lines.append(
                f"| {r.table} | {', '.join(r.files)} | {r.rows_in} | {r.rows_valid} | {r.rows_quarantined}{flag} |"
            )
        lines.append("")
    for layer in ("silver", "gold"):
        for f in sorted((output / layer).glob("*.parquet")):
            frame = pl.read_parquet(f)
            lines += [
                f"## {layer}.{f.stem} — {frame.height} rows",
                "",
                "| Column | Type | Nulls | Min | Max |",
                "|---|---|---|---|---|",
                *profile(frame),
                "",
            ]
    qdir = output / "quarantine"
    bad = sorted(qdir.glob("*.csv")) if qdir.exists() else []
    if bad:
        lines += ["## Quarantine", ""]
        for f in bad:
            frame = pl.read_csv(f, infer_schema=False)
            lines += [f"### {f.stem} — {frame.height} rows", ""]
            lines += [f"- `{row['customer_id']}`: {row['_error']}" for row in frame.head(20).iter_rows(named=True)]
            lines.append("")
    target = output / "quality_report.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    return target
