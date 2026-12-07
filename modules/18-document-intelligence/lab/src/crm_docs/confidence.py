"""How sure are we about each field? Where the value was read, and whether it passed the checks.

- A value found on the page takes the confidence of its line: 1.0 from a text layer, the OCR score
  from a scan. "Found" means a whole cell (the text between colons and column gaps) equals the
  value, so 40 seats is not "found" inside EUR 1,054.00.
- A value that is nowhere on the page (the model reformatted it, or made it up) gets NOT_ON_PAGE.
- A field that failed a check gets at most FAILED_CHECK: whatever the reader thought, a person looks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from crm_docs.read import Page
from crm_docs.rules import squash
from crm_docs.validate import Issue

NOT_ON_PAGE = 0.5
FAILED_CHECK = 0.4


@dataclass
class FieldScore:
    """A field's confidence and the reasons it is not 1.0."""

    confidence: float
    reasons: list[str] = field(default_factory=list)


def spellings(value: object) -> list[str]:
    """How a value may appear on the page, squashed: 1044 -> '104400'; a date -> ISO and '3november2026'."""
    if isinstance(value, Decimal):
        return [squash(f"{value:,.2f}")]
    if isinstance(value, date):
        return [squash(value.isoformat()), squash(f"{value.day}{value:%B%Y}")]
    return [squash(str(value))]


def cells(text: str) -> set[str]:
    """A line's cells, squashed: 'Monthly total:  EUR 1,044.00' -> {'monthlytotal', 'eur104400'}."""
    return {squash(c) for c in re.split(r":|\s{2,}", text) if squash(c)}


def located(value: object, page: Page) -> float | None:
    """The best confidence of a line with a cell equal to the value (with or without 'EUR'), or None."""
    wanted = {w for s in spellings(value) if s for w in (s, f"eur{s}")}
    scores = [line.confidence for line in page.lines if cells(line.text) & wanted]
    return max(scores) if scores else None


def score_fields(record: BaseModel, page: Page, issues: list[Issue]) -> dict[str, FieldScore]:
    """One FieldScore per field of the record."""
    scores: dict[str, FieldScore] = {}
    for name, value in record:
        if value is None or value == []:
            scores[name] = FieldScore(0.0, ["not found on the page"])
            continue
        parts = [value] if name != "lines" else [p for item in value for p in (item.description, item.amount) if p]
        found = [located(p, page) for p in parts]
        if any(f is None for f in found):
            scores[name] = FieldScore(NOT_ON_PAGE, ["value not found on the page as written"])
        else:
            score = min(f for f in found if f is not None)
            reason = [] if score == 1.0 else [f"read with OCR confidence {score:.2f}"]
            scores[name] = FieldScore(score, reason)
    for issue in issues:
        if issue.field in scores and issue.message != "not found on the page":
            score = scores[issue.field]
            score.confidence = min(score.confidence, FAILED_CHECK)
            score.reasons.append(f"check failed: {issue.message}")
    return scores
