"""`crm-rag` command: index, search, ask, compare."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

from crm_rag.config import LAB_DIR, get_settings
from crm_rag.rag import answer, build_index, load_index
from crm_rag.search import Retriever

MODES = ("keyword", "vector", "hybrid")


def hit_rate(questions: list[dict], chunks: list, retriever: Retriever, mode: str, k: int) -> float:
    """Share of questions whose expected document is among the top k chunks."""
    hits = 0
    for q in questions:
        expected = q["source"] if isinstance(q["source"], list) else [q["source"]]
        found = {chunks[i].source for i, _ in retriever.top(q["question"], k, mode)}
        hits += bool(found & set(expected))
    return hits / len(questions)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--scenario", default="acme_crm", help="acme_crm or course_docs")
    parser = argparse.ArgumentParser(prog="crm-rag", description="RAG over Acme's knowledge base or this course.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index", parents=[common], help="chunk and embed the documents")
    for name in ("search", "ask"):
        help_ = "show retrieved chunks" if name == "search" else "answer with citations"
        p = sub.add_parser(name, parents=[common], help=help_)
        p.add_argument("question")
        p.add_argument("--mode", choices=MODES, default="hybrid")
    sub.add_parser("compare", parents=[common], help="retrieval hit rate per mode on the golden questions")
    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "index":
        build_index(settings, args.scenario)
        return 0
    chunks, retriever = load_index(settings, args.scenario)
    k = settings.top_k
    if args.command == "search":
        for rank, (i, score) in enumerate(retriever.top(args.question, k, args.mode), 1):
            first_line = chunks[i].text.splitlines()[1] if "\n" in chunks[i].text else ""
            print(f"{rank}. {score:6.3f}  {chunks[i].source} | {chunks[i].section}\n      {first_line[:100]}")  # noqa: T201
    elif args.command == "ask":
        result = answer(args.question, chunks, retriever, k, mode=args.mode)
        print(f"{result.text}\n\n{result.stats()}")  # noqa: T201
    else:
        path: Path = LAB_DIR / "questions" / f"{args.scenario}.yaml"
        questions = yaml.safe_load(path.read_text(encoding="utf-8"))
        print(f"{len(questions)} questions · hit = expected document in the top {k} chunks")  # noqa: T201
        for mode in MODES:
            print(f"  {mode:8} {hit_rate(questions, chunks, retriever, mode, k):5.0%}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
