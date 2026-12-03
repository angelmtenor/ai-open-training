"""The quality gate: the checks a batch must pass before anything downstream sees it.

Module 03's contracts already split every row into valid and quarantined. A few bad rows are
normal and stay in quarantine; a lot of them means the source is broken, and publishing would
quietly feed wrong numbers to the model and to people. The gate turns that into a decision.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from crm_data.ingest import TableResult

from crm_platform.config import Settings


@dataclass(frozen=True)
class Check:
    """One check, its result and a sentence for the logs."""

    name: str
    ok: bool
    detail: str


def check_batch(
    settings: Settings,
    results: list[TableResult],
    landed: set[str],
    expected: set[str],
    customers: int,
    previous_customers: int | None,
) -> list[Check]:
    """Every table landed, few bad rows in each, and no customers vanished since the last publish."""
    missing = sorted(expected - landed)
    checks = [Check("all tables landed", not missing, f"missing: {', '.join(missing)}" if missing else "5 of 5")]
    for r in results:
        pct = 100 * r.rows_quarantined / max(r.rows_in, 1)
        checks.append(
            Check(
                f"{r.table}: quarantine ≤ {settings.max_quarantine_pct:g}%",
                pct <= settings.max_quarantine_pct,
                f"{r.rows_quarantined} of {r.rows_in} rows ({pct:.1f}%)",
            )
        )
    if previous_customers:
        shrink = 100 * (previous_customers - customers) / previous_customers
        checks.append(
            Check(
                f"customers shrink ≤ {settings.max_shrink_pct:g}%",
                shrink <= settings.max_shrink_pct,
                f"{previous_customers} → {customers}",
            )
        )
    return checks


def as_dicts(checks: list[Check]) -> list[dict]:
    """For the run's lineage record."""
    return [asdict(c) for c in checks]
