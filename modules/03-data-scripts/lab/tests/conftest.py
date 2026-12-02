from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest

from crm_data.config import REPO_ROOT
from crm_data.scenario import Scenario, load_scenario

SCENARIO = REPO_ROOT / "scenarios" / "acme_crm"


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def mini_scenario(tmp_path) -> Scenario:
    """A copy of the real scenario.yaml with a tiny, hand-made dataset (2 customers)."""
    root = tmp_path / "scenario"
    root.mkdir()
    shutil.copy(SCENARIO / "scenario.yaml", root / "scenario.yaml")
    raw = root / "data" / "raw"
    write_csv(
        raw / "customers.csv",
        [
            {
                "customer_id": "C0001",
                "name": "Stays Co",
                "industry": "Retail",
                "country": "Spain",
                "signup_date": "2024-01-10",
                "account_manager": "Alex Rivera",
            },
            {
                "customer_id": "C0002",
                "name": "Leaves Co",
                "industry": "Media",
                "country": "Italy",
                "signup_date": "2024-03-05",
                "account_manager": "Sam Okafor",
            },
        ],
    )
    write_csv(
        raw / "subscriptions.csv",
        [
            {
                "customer_id": "C0001",
                "plan": "business",
                "seats": "10",
                "addons": "Acme Insights;Acme Guard",
                "discount_pct": "0",
                "mrr_eur": "290",
                "start_date": "2024-01-10",
                "end_date": "",
                "status": "active",
                "cancellation_reason": "",
            },
            {
                "customer_id": "C0002",
                "plan": "starter",
                "seats": "5",
                "addons": "",
                "discount_pct": "0",
                "mrr_eur": "60",
                "start_date": "2024-03-05",
                "end_date": "2026-03-31",
                "status": "churned",
                "cancellation_reason": "price",
            },
        ],
    )
    usage = []
    for cid, seats, active in (("C0001", 10, 8), ("C0002", 5, 1)):
        for month in (
            "2025-07-01",
            "2025-08-01",
            "2025-09-01",
            "2025-10-01",
            "2025-11-01",
            "2025-12-01",
            "2026-01-01",
        ):  # January is AFTER the first snapshot: it must not leak into its features
            usage.append(
                {
                    "customer_id": cid,
                    "month": month,
                    "seats": seats,
                    "active_users": seats if month == "2026-01-01" else active,
                    "sessions": 40,
                    "api_calls": 0,
                    "features_used": 10,
                    "tickets_opened": 1,
                }
            )
    write_csv(raw / "monthly_usage.csv", usage)
    write_csv(
        raw / "interactions.csv",
        [
            {
                "interaction_id": "I00001",
                "customer_id": "C0002",
                "date": "2025-11-20",
                "channel": "ticket",
                "topic": "bug",
                "author": "Support",
                "text": "Sync errors again.",
            },
        ],
    )
    write_csv(
        raw / "nps_responses.csv",
        [
            {"customer_id": "C0001", "date": "2025-09-30", "score": "9", "comment": ""},
            {"customer_id": "C0001", "date": "2025-12-31", "score": "10", "comment": "Great"},
        ],
    )
    return load_scenario(root)
