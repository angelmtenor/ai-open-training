"""The human in the loop: a person confirms or fixes each low-confidence field.

Every reviewed document is saved in the golden set's format, so a person's corrections become new
labelled examples: copy them into golden/documents.yaml once you trust them.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from crm_docs import rules
from crm_docs.pipeline import Processed

Ask = Callable[[str], str]


def show(value: object) -> str:
    """A value as a person types it."""
    if isinstance(value, list):
        return "; ".join(
            f"{i.description} | {i.quantity} | {i.unit_price} | {i.amount}" for i in value
        )  # one line per invoice line, cells split by |
    return "" if value is None else str(value)


def parse_answer(name: str, text: str) -> object:
    """What a person typed, as the field's type. Invoice lines: 'desc | qty | price | amount; …'."""
    if name != "lines":
        return rules.parse_value(name, text)
    items = []
    for row in filter(None, (r.strip() for r in text.split(";"))):
        desc, qty, price, amount = ([*(c.strip() for c in row.split("|")), "", "", ""])[:4]
        items.append(
            {
                "description": desc or None,
                "quantity": rules.parse_int(qty),
                "unit_price": rules.parse_money(price),
                "amount": rules.parse_money(amount),
            }
        )
    return items


def review(processed: list[Processed], ask: Ask | None = None) -> list[dict[str, Any]]:
    """Ask about every field below the threshold. Enter keeps the value; anything else replaces it."""
    ask = ask or input
    reviewed = []
    for doc in processed:
        if not doc.review_fields:
            continue
        print(f"\n── {doc.doc_id} ({doc.kind.replace('_', ' ')}, {doc.page.method})")
        values = dict(doc.record)
        for name in doc.review_fields:
            score = doc.scores[name]
            print(f"  {name} = {show(values[name]) or '(empty)'}   confidence {score.confidence:.2f}")
            for reason in score.reasons:
                print(f"    · {reason}")
            answer = ask("    Enter to keep, or type the right value: ").strip()
            if answer:
                values[name] = parse_answer(name, answer)
        record = type(doc.record).model_validate(values)
        reviewed.append(
            {"id": doc.doc_id, "type": doc.kind, "reviewed": doc.review_fields, "fields": _plain(dict(record))}
        )
    return reviewed


def _plain(value: Any) -> Any:  # noqa: ANN401 - any record value
    """YAML-friendly values: dates and amounts as the golden set writes them."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(dict(v)) if isinstance(v, BaseModel) else _plain(v) for v in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value
    return value


def save(reviewed: list[dict[str, Any]], path: Path) -> None:
    """Write the reviewed records in the golden set's format."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump({"documents": reviewed}, sort_keys=False, allow_unicode=True)
    path.write_text("# Reviewed by a person with `make review`. Check, then copy into golden/.\n" + text, "utf-8")
