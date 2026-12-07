"""Checks the model cannot make: the numbers add up, the dates make sense, the customer exists.

A failed check does not throw the document away. It marks the field, and the field goes to a person.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from crm_docs.rules import squash

PRICES = {"starter": Decimal(12), "business": Decimal(29), "enterprise": Decimal(49)}  # EUR per seat and month
EARLIEST = date(2020, 1, 1)
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Issue:
    """One failed check, on one field."""

    field: str
    message: str


@lru_cache
def crm_customers(crm_dir: Path) -> dict[str, str]:
    """Customer ID -> name, from the CRM."""
    with (crm_dir / "customers.csv").open(encoding="utf-8") as f:
        return {row["customer_id"]: row["name"] for row in csv.DictReader(f)}


def _customer(record: BaseModel, customers: dict[str, str]) -> list[Issue]:
    cid, name = getattr(record, "customer_id", None), getattr(record, "customer_name", None)
    if cid is None or name is None:
        return []
    if cid not in customers:
        return [Issue("customer_id", f"{cid} is not a customer in the CRM")]
    if squash(name) != squash(customers[cid]):
        return [Issue("customer_name", f"the CRM says {cid} is {customers[cid]}")]
    return []


def _dates(record: BaseModel, as_of: date) -> list[Issue]:
    issues = []
    for field in ("order_date", "invoice_date", "due_date"):
        value = getattr(record, field, None)
        if value and field != "due_date" and not EARLIEST <= value <= as_of:
            issues.append(Issue(field, f"{value} is outside {EARLIEST} … {as_of}"))
    issued, due = getattr(record, "invoice_date", None), getattr(record, "due_date", None)
    if issued and due and due < issued:
        issues.append(Issue("due_date", f"due {due} is before the invoice date {issued}"))
    return issues


def _order_total(record: BaseModel) -> list[Issue]:
    plan, seats = getattr(record, "plan", None), getattr(record, "seats", None)
    discount, total = getattr(record, "discount_pct", None), getattr(record, "monthly_total", None)
    if plan is None or seats is None or discount is None or total is None:
        return []
    price = PRICES.get(squash(plan))  # 'Business', 'business' and 'BUSINESS' are the same plan
    if price is None:
        return [Issue("plan", f"unknown plan {plan!r}")]
    expected = (seats * price * (100 - discount) / 100).quantize(CENT)
    return [] if total == expected else [Issue("monthly_total", f"{seats} × {price} - {discount}% = {expected}")]


def _invoice_totals(record: BaseModel) -> list[Issue]:
    issues = []
    lines = getattr(record, "lines", [])
    if any(i.quantity is None or i.unit_price is None or i.amount is None for i in lines):
        issues.append(Issue("lines", "a line is missing its quantity, unit price or amount"))
    elif any(i.quantity * i.unit_price != i.amount for i in lines):
        issues.append(Issue("lines", "a line's quantity × unit price is not its amount"))
    subtotal, vat, total = (getattr(record, f, None) for f in ("subtotal", "vat", "total"))
    if lines and subtotal is not None and all(i.amount is not None for i in lines):
        expected = sum((i.amount for i in lines if i.amount is not None), Decimal(0))
        if subtotal != expected:
            issues.append(Issue("subtotal", f"the lines add up to {expected}"))
    if subtotal is not None and vat is not None and total is not None and subtotal + vat != total:
        issues.append(Issue("total", f"{subtotal} + {vat} = {subtotal + vat}"))
    return issues


def validate(record: BaseModel, crm_dir: Path, as_of: date) -> list[Issue]:
    """Every check that applies to this record."""
    issues = [Issue(f, "not found on the page") for f, v in record if v is None or v == []]
    issues += _customer(record, crm_customers(crm_dir)) + _dates(record, as_of)
    issues += _order_total(record) if "monthly_total" in type(record).model_fields else _invoice_totals(record)
    return issues
