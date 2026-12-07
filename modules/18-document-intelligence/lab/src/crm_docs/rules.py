"""The baseline extractor: rules, no model. Free, instant, and a bar the LLM has to beat.

OCR text is messy: spaces disappear ("CustomerID:C0754"), letters swap ("lnvoice", "CO008"). So the
rules compare labels loosely, after normalising, and repair values with what the schema knows (a
customer ID is a C and four digits).
"""

from __future__ import annotations

import difflib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel

from crm_docs.documents import SCHEMAS, LineItem

LABELS = {
    "order_form": {
        "customerid": "customer_id",
        "customername": "customer_name",
        "orderdate": "order_date",
        "plan": "plan",
        "seats": "seats",
        "discount": "discount_pct",
        "monthlytotal": "monthly_total",
    },
    "invoice": {
        "invoicenumber": "invoice_number",
        "customerid": "customer_id",
        "customername": "customer_name",
        "invoicedate": "invoice_date",
        "duedate": "due_date",
        "subtotal": "subtotal",
        "vat21": "vat",
        "total": "total",
    },
}
MONEY = re.compile(r"(?:EUR|€)?\s*(-?[\d.,]*\d)")


def squash(text: str) -> str:
    """Lowercase letters and digits only: 'Customer ID:' and 'CustomerID' compare equal."""
    return re.sub(r"[^0-9a-z]", "", text.lower())


def doc_type(text: str) -> str:
    """Invoice or order form, from the page title."""
    return "invoice" if "invoice" in squash(text) else "order_form"


def parse_money(text: str) -> Decimal | None:
    """'EUR1,044.00', 'EUR 1.044.00' or '1044' -> Decimal('1044.00')."""
    found = MONEY.search(text)
    if not found:
        return None
    digits = found.group(1)
    whole, _, cents = digits.rpartition(".") if re.search(r"\.\d{2}$", digits) else (digits, "", "00")
    try:
        return Decimal(f"{re.sub(r'[.,]', '', whole) or '0'}.{cents}")
    except InvalidOperation:
        return None


def parse_date(text: str) -> date | None:
    """'2026-11-03', '3 November 2026' or '3November2026' (OCR) -> date(2026, 11, 3)."""
    if iso := re.search(r"(\d{4})-(\d{2})-(\d{2})", text):
        try:
            return date(*map(int, iso.groups()))
        except ValueError:
            return None
    if long := re.search(r"(\d{1,2})\s*([A-Za-z]+)\s*(\d{4})", text):
        try:
            return datetime.strptime(" ".join(long.groups()), "%d %B %Y").date()
        except ValueError:
            return None
    return None


def parse_int(text: str) -> int | None:
    """The first whole number: '40', '10%' -> 40, 10."""
    found = re.search(r"\d+", text.replace("O", "0"))
    return int(found.group()) if found else None


def parse_customer_id(text: str) -> str | None:
    """A C and four digits, repairing the classic OCR swaps (O for 0, I or l for 1)."""
    candidate = squash(text).upper()
    if not candidate.startswith("C"):
        return None
    digits = candidate[1:5].translate(str.maketrans("OIL", "011"))
    return f"C{digits}" if re.fullmatch(r"\d{4}", digits) else None


def parse_value(field: str, text: str) -> object:
    """One field's value, by the type the schema expects."""
    if field == "customer_id":
        return parse_customer_id(text)
    if field.endswith("_date"):
        return parse_date(text)
    if field in {"seats", "discount_pct"}:
        return parse_int(text)
    if field in {"monthly_total", "subtotal", "vat", "total"}:
        return parse_money(text)
    if field == "plan":
        return squash(text) or None
    value = text.strip()
    return value or None


def table_rows(lines: list[str]) -> list[LineItem]:
    """Rows between the 'Description' header and 'Subtotal'.

    A line holding only an amount (a scan split the row) joins the row above it.
    """
    rows: list[list[str]] = []
    inside = False
    for line in lines:
        key = squash(line)
        if key.startswith("description"):
            inside = True
            continue
        if not inside or key == "amount":
            continue
        if key.startswith("subtotal"):
            break
        cells = [c for c in re.split(r"\s{2,}", line.strip()) if c]
        if rows and all(MONEY.fullmatch(c.strip()) for c in cells):
            rows[-1] += cells
        else:
            rows.append(cells)
    items = []
    for cells in rows:
        money = [c for c in cells[1:] if c.upper().startswith(("EUR", "€"))]
        numbers = [c for c in cells[1:] if c not in money]
        items.append(
            LineItem(
                description=cells[0],
                quantity=parse_int(numbers[0]) if numbers else None,
                unit_price=parse_money(money[0]) if len(money) > 1 else None,
                amount=parse_money(money[-1]) if money else None,
            )
        )
    return items


def extract(text: str, kind: str) -> BaseModel:
    """Fill the schema for `kind` from the page text."""
    labels = LABELS[kind]
    values: dict[str, object] = {}
    lines = text.splitlines()
    for line in lines:
        label, sep, value = line.partition(":")
        if not sep:
            continue
        match = difflib.get_close_matches(squash(label), labels, n=1, cutoff=0.8)
        if match and labels[match[0]] not in values:
            values[labels[match[0]]] = parse_value(labels[match[0]], value)
    if kind == "invoice":
        values["lines"] = table_rows(lines)
    return SCHEMAS[kind].model_validate(values)
