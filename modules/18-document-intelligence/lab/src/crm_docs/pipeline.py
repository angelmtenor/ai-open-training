"""Read → extract → validate → score, for one document or the whole golden set; and the eval.

Accuracy is exact match after normalisation, field by field: 'Bluecrest Motors' and 'BluecrestMotors'
are the same name, 1044 and 1044.00 the same amount. Calibration asks whether the confidence means
something: the fields we trust must be right, and the wrong ones must go to a person.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml
from crm_llm.llm import LLM
from pydantic import BaseModel

from crm_docs import rules
from crm_docs.confidence import FieldScore, score_fields
from crm_docs.config import Settings
from crm_docs.documents import GoldenDocument
from crm_docs.extract import Extractor, extract
from crm_docs.generate import generate
from crm_docs.read import Page, read
from crm_docs.validate import Issue, crm_customers, validate

BINS = ((0.0, 0.5), (0.5, 0.9), (0.9, 0.95), (0.95, 0.99), (0.99, 1.01))


@dataclass
class Processed:
    """Everything the pipeline knows about one document."""

    doc_id: str
    kind: str
    page: Page
    record: BaseModel
    issues: list[Issue]
    scores: dict[str, FieldScore]
    review_below: float

    def needs_review(self, name: str) -> bool:
        """True if a person must confirm this field."""
        return self.scores[name].confidence < self.review_below

    @property
    def review_fields(self) -> list[str]:
        """The fields a person must confirm, in schema order."""
        return [name for name in self.scores if self.needs_review(name)]


def ensure_documents(settings: Settings, docs: list[GoldenDocument]) -> None:
    """Write the PDFs if they are not there yet (`make documents` does it explicitly)."""
    if not all((settings.documents_dir / f"{d.id}.pdf").exists() for d in docs):
        generate(docs, settings.documents_dir)


def canonical_name(record: BaseModel, settings: Settings) -> None:
    """Reference data repairs what OCR broke: a name that matches the CRM once squashed takes the CRM's spelling."""
    cid, name = getattr(record, "customer_id", None), getattr(record, "customer_name", None)
    known = crm_customers(settings.crm_dir).get(cid or "")
    if name and known and rules.squash(name) == rules.squash(known):
        record.customer_name = known  # type: ignore[attr-defined]


def process(path: Path, settings: Settings, extractor: Extractor = "rules", llm: LLM | None = None) -> Processed:
    """One document through the whole pipeline."""
    page = read(path)
    kind = rules.doc_type(page.text)
    record = extract(page.text, kind, extractor, llm)
    canonical_name(record, settings)
    issues = validate(record, settings.crm_dir, settings.as_of)
    return Processed(path.stem, kind, page, record, issues, score_fields(record, page, issues), settings.review_below)


def normalise(value: object) -> object:
    """The form two values are compared in."""
    if value is None or value == []:
        return None
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, list):
        return [tuple(normalise(v) for _, v in item) for item in value]
    return rules.squash(str(value))


@dataclass
class FieldResult:
    """One field of one document, scored against the golden truth."""

    doc_id: str
    kind: str
    name: str
    correct: bool
    confidence: float
    reviewed: bool


@dataclass
class Report:
    """The eval: field results, metrics and the gate."""

    fields: list[FieldResult]
    thresholds: dict[str, float]
    metrics: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Compute every metric once."""
        auto = [f for f in self.fields if not f.reviewed]
        wrong = [f for f in self.fields if not f.correct]
        self.metrics = {
            "accuracy": _share(self.fields),
            **{f"accuracy.{k}": _share([f for f in self.fields if f.kind == k]) for k in self.kinds},
            "straight_through.rate": len(auto) / max(1, len(self.fields)),
            "straight_through.accuracy": _share(auto),
            "review.catches_errors": sum(f.reviewed for f in wrong) / len(wrong) if wrong else 1.0,
        }

    @property
    def kinds(self) -> list[str]:
        """Document types present."""
        return sorted({f.kind for f in self.fields})

    def failures(self) -> list[str]:
        """Each metric below its minimum."""
        return [f"{k} = {self.metrics[k]:.2f} (limit {v})" for k, v in self.thresholds.items() if self.metrics[k] < v]

    def per_field(self) -> dict[str, tuple[int, float]]:
        """Field name -> (count, accuracy)."""
        names = dict.fromkeys(f.name for f in self.fields)
        return {n: (len(r := [f for f in self.fields if f.name == n]), _share(r)) for n in names}

    def calibration(self) -> list[tuple[str, int, float]]:
        """(confidence bin, fields in it, accuracy): high confidence should mean right."""
        out = []
        for low, high in BINS:
            inside = [f for f in self.fields if low <= f.confidence < high]
            if inside:
                out.append((f"{low:.2f}–{min(high, 1.0):.2f}", len(inside), _share(inside)))
        return out


def _share(results: list[FieldResult]) -> float:
    return sum(r.correct for r in results) / len(results) if results else 1.0


def compare(processed: Processed, truth: BaseModel) -> list[FieldResult]:
    """Field by field, against the golden truth."""
    return [
        FieldResult(
            processed.doc_id,
            processed.kind,
            name,
            normalise(value) == normalise(getattr(truth, name)),
            processed.scores[name].confidence,
            processed.needs_review(name),
        )
        for name, value in processed.record
    ]


def load_thresholds(path: Path) -> dict[str, float]:
    """The gate's minimums."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def evaluate(
    settings: Settings,
    docs: list[GoldenDocument],
    extractor: Extractor = "rules",
    llm: LLM | None = None,
    thresholds: Path | None = None,
) -> tuple[Report, list[Processed]]:
    """Run every golden document and score it."""
    ensure_documents(settings, docs)
    processed = [process(settings.documents_dir / f"{d.id}.pdf", settings, extractor, llm) for d in docs]
    results = [r for p, d in zip(processed, docs, strict=True) for r in compare(p, d.truth())]
    gate = load_thresholds(thresholds or settings.golden.parents[1] / "thresholds.yaml")
    return Report(results, gate), processed
