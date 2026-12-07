"""crm-docs: generate, read, compare, extract, review and evaluate documents."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from crm_docs.config import Settings
from crm_docs.documents import load_golden
from crm_docs.generate import generate
from crm_docs.pipeline import Processed, ensure_documents, evaluate, process
from crm_docs.read import read
from crm_docs.review import review, save, show


def _doc_path(settings: Settings, doc_id: str) -> Path:
    docs = load_golden(settings.golden)
    ensure_documents(settings, docs)
    path = settings.documents_dir / f"{doc_id.upper()}.pdf"
    if not path.exists():
        raise SystemExit(f"no document {doc_id}: try one of {', '.join(d.id for d in docs)}")
    return path


def cmd_generate(settings: Settings, _args: argparse.Namespace) -> int:
    """Write every golden document as a PDF."""
    docs = load_golden(settings.golden)
    paths = generate(docs, settings.documents_dir)
    for doc, path in zip(docs, paths, strict=True):
        print(f"{path.relative_to(settings.output_dir.parent)}  {doc.type:<10}  {doc.scan or 'typed'}")
    print(f"✓ {len(paths)} documents")
    return 0


def cmd_read(settings: Settings, args: argparse.Namespace) -> int:
    """Print a document's lines with their confidence."""
    page = read(_doc_path(settings, args.doc))
    print(f"{args.doc.upper()} · read with: {page.method} · {len(page.lines)} lines\n")
    for line in page.lines:
        print(f"{line.confidence:.2f}  {line.text}")
    return 0


def cmd_compare(settings: Settings, args: argparse.Namespace) -> int:
    """Print a page's text layer next to OCR of the same page."""
    path = _doc_path(settings, args.doc)
    layer, ocr = read(path), read(path, force_ocr=True)
    if layer.method == "ocr":
        print(f"{args.doc.upper()} has no text layer: it is a scan, so OCR is the only way to read it.\n")
    width = max((len(line.text) for line in layer.lines), default=0) + 2
    print(f"{layer.method.upper():<{width}}OCR (confidence)")
    for i in range(max(len(layer.lines), len(ocr.lines))):
        left = layer.lines[i].text if i < len(layer.lines) else ""
        right = f"{ocr.lines[i].confidence:.2f}  {ocr.lines[i].text}" if i < len(ocr.lines) else ""
        print(f"{left:<{width}}{right}")
    return 0


def print_processed(p: Processed) -> None:
    """One document's fields, confidence and decision."""
    print(f"{p.doc_id} · {p.kind.replace('_', ' ')} · read with {p.page.method}\n")
    for name, value in p.record:
        score = p.scores[name]
        decision = "REVIEW" if p.needs_review(name) else "ok"
        print(f"  {decision:<6} {score.confidence:.2f}  {name:<15} {show(value)}")
        for reason in score.reasons if p.needs_review(name) else []:
            print(f"                {'':<15} · {reason}")


def cmd_extract(settings: Settings, args: argparse.Namespace) -> int:
    """Extract, validate and score one document."""
    print_processed(process(_doc_path(settings, args.doc), settings, args.extractor))
    return 0


def cmd_review(settings: Settings, args: argparse.Namespace) -> int:
    """Ask a person about every low-confidence field, then save the reviewed records."""
    docs = load_golden(settings.golden)
    ensure_documents(settings, docs)
    processed = [process(settings.documents_dir / f"{d.id}.pdf", settings, args.extractor) for d in docs]
    queue = sum(len(p.review_fields) for p in processed)
    print(f"{queue} fields to review in {sum(bool(p.review_fields) for p in processed)} documents")
    reviewed = review(processed)
    out = settings.output_dir / "reviewed.yaml"
    save(reviewed, out)
    print(f"\n✓ {len(reviewed)} reviewed documents saved to {out.relative_to(settings.output_dir.parent)}")
    return 0


def cmd_eval(settings: Settings, args: argparse.Namespace) -> int:
    """Score every golden document and apply the quality gate. Exit code 1 if it fails."""
    report, processed = evaluate(settings, load_golden(settings.golden), args.extractor)
    print(f"extractor: {args.extractor} · review below confidence {settings.review_below}\n")
    print(f"{'field':<16}{'n':>4}{'accuracy':>10}")
    for name, (n, acc) in report.per_field().items():
        print(f"{name:<16}{n:>4}{acc:>10.2f}")
    print(f"\n{'confidence':<12}{'fields':>7}{'accuracy':>10}")
    for label, n, acc in report.calibration():
        print(f"{label:<12}{n:>7}{acc:>10.2f}")
    print(f"\n{'metric':<28}score")
    for name, value in report.metrics.items():
        print(f"{name:<28}{value:.2f}")
    wrong = [
        f"{f.doc_id}.{f.name}{' (reviewed)' if f.reviewed else ' (SLIPPED THROUGH)'}"
        for f in report.fields
        if not f.correct
    ]
    print(f"\nwrong fields: {', '.join(wrong) or 'none'}")
    queue = {p.doc_id: p.review_fields for p in processed if p.review_fields}
    out = settings.output_dir / "last_eval.json"
    out.write_text(json.dumps({"metrics": report.metrics, "review_queue": queue}, indent=2), "utf-8")
    for failure in report.failures():
        print(f"✗ {failure}")
    print("✗ quality gate FAILED" if report.failures() else "✓ quality gate passed")
    return 1 if report.failures() else 0


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-docs", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("generate", help="write the golden documents as PDFs")
    for name in ("read", "compare"):
        sub.add_parser(name).add_argument("doc")
    extract_parser = sub.add_parser("extract")
    extract_parser.add_argument("doc")
    for p in (extract_parser, sub.add_parser("review"), sub.add_parser("eval")):
        p.add_argument("--extractor", choices=["rules", "llm"], default="rules")
    args = parser.parse_args(argv)
    commands = {
        "generate": cmd_generate,
        "read": cmd_read,
        "compare": cmd_compare,
        "extract": cmd_extract,
        "review": cmd_review,
        "eval": cmd_eval,
    }
    return commands[args.command](Settings(), args)
