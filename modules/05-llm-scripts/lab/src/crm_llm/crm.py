"""Read the Acme CRM data and turn one account into a short text brief for the LLM.

Plain CSV and the standard library on purpose: this module is about LLMs, not data pipelines.
Everything is "as of" a date, like module 04's test snapshot, so the brief never shows the future.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

AS_OF = date(2026, 6, 30)


class CRM:
    """Read-only access to the raw CRM tables."""

    def __init__(self, data_dir: Path, as_of: date = AS_OF) -> None:
        """Load the five tables once."""
        self.as_of = as_of
        self.tables = {
            name: list(csv.DictReader((data_dir / f"{name}.csv").open(encoding="utf-8")))
            for name in ("customers", "subscriptions", "monthly_usage", "interactions", "nps_responses")
        }

    def _rows(self, table: str, customer_id: str, date_col: str) -> list[dict]:
        rows = [r for r in self.tables[table] if r["customer_id"] == customer_id and r[date_col] <= str(self.as_of)]
        return sorted(rows, key=lambda r: r[date_col])

    def is_active(self, customer_id: str) -> bool:
        """Signed up and not yet churned on the as-of date."""
        sub = next((s for s in self.tables["subscriptions"] if s["customer_id"] == customer_id), None)
        if sub is None or sub["start_date"] > str(self.as_of):
            return False
        return not sub["end_date"] or sub["end_date"] > str(self.as_of)

    def find(self, query: str, limit: int = 10) -> list[dict]:
        """Active customers whose name contains the query (case-insensitive)."""
        plans = {s["customer_id"]: s["plan"] for s in self.tables["subscriptions"]}
        hits = [
            {"customer_id": c["customer_id"], "name": c["name"], "plan": plans[c["customer_id"]]}
            for c in self.tables["customers"]
            if query.lower() in c["name"].lower() and self.is_active(c["customer_id"])
        ]
        return hits[:limit]

    def brief(self, customer_id: str) -> str:
        """Everything an account manager would glance at, in ~25 lines of text."""
        if not self.is_active(customer_id):
            raise KeyError(f"{customer_id} is not an active customer on {self.as_of}")
        cust = next(c for c in self.tables["customers"] if c["customer_id"] == customer_id)
        sub = next(s for s in self.tables["subscriptions"] if s["customer_id"] == customer_id)
        usage = self._rows("monthly_usage", customer_id, "month")[-3:]
        notes = self._rows("interactions", customer_id, "date")[-5:]
        nps = self._rows("nps_responses", customer_id, "date")[-1:]
        active = sum(int(u["active_users"]) for u in usage) / max(1, sum(int(u["seats"]) for u in usage))
        lines = [
            f"Customer {customer_id}: {cust['name']} ({cust['industry']}, {cust['country']})",
            f"Account manager: {cust['account_manager']} · customer since {sub['start_date']}",
            f"Plan: {sub['plan']} · {sub['seats']} seats · add-ons: {sub['addons'] or 'none'}"
            f" · discount {sub['discount_pct']}% · MRR €{float(sub['mrr_eur']):,.0f}",
            f"Last 3 months: {active:.0%} of seats active · "
            f"{sum(int(u['tickets_opened']) for u in usage)} support tickets · "
            f"features used per month: {', '.join(u['features_used'] for u in usage)}",
            f"Last NPS: {nps[0]['score']}/10 on {nps[0]['date']} · {nps[0]['comment'] or '(no comment)'}"
            if nps
            else "Last NPS: never answered",
            f"Last {len(notes)} interactions:",
            *[f"- {n['date']} {n['channel']} [{n['topic']}] {n['text']}" for n in notes],
            f"(Data as of {self.as_of}.)",
        ]
        return "\n".join(lines)
