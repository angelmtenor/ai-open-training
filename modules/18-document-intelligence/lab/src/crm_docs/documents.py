"""The golden set (golden/documents.yaml) and the schemas extraction fills.

Every field is optional: "I could not read it" is a real answer, and it sends the field to a person
instead of failing the whole document.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel

DocType = Literal["order_form", "invoice"]


class OrderForm(BaseModel):
    """A customer's order for a plan."""

    customer_id: str | None = None
    customer_name: str | None = None
    order_date: date | None = None
    plan: str | None = None
    seats: int | None = None
    discount_pct: int | None = None
    monthly_total: Decimal | None = None


class LineItem(BaseModel):
    """One row of an invoice's table."""

    description: str | None = None
    quantity: int | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = None


class Invoice(BaseModel):
    """An invoice Acme Cloud sent, as it came back (for example, attached to a payment query)."""

    invoice_number: str | None = None
    customer_id: str | None = None
    customer_name: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    lines: list[LineItem] = []
    subtotal: Decimal | None = None
    vat: Decimal | None = None
    total: Decimal | None = None


SCHEMAS: dict[str, type[BaseModel]] = {"order_form": OrderForm, "invoice": Invoice}


class GoldenDocument(BaseModel):
    """One labelled document: what is printed on it, and how it was 'scanned'."""

    id: str
    type: DocType
    scan: Literal["light", "heavy"] | None = None
    fields: dict[str, Any]

    def truth(self) -> BaseModel:
        """The printed fields, as the same schema the extractor fills."""
        return SCHEMAS[self.type].model_validate(self.fields)


def load_golden(path: Path) -> list[GoldenDocument]:
    """Every labelled document, in file order."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [GoldenDocument.model_validate(d) for d in data["documents"]]
