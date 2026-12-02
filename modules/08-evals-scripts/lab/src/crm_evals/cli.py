"""`crm-evals run`: run the suites, print the scores, append the history, enforce the gate."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import yaml
from crm_llm.config import Settings as LLMSettings
from crm_llm.crm import CRM
from crm_llm.llm import LLM
from crm_rag.config import LAB_DIR as RAG_LAB
from crm_rag.config import Settings as RAGSettings
from crm_rag.rag import load_index

from crm_evals import suites
from crm_evals.meter import Meter
from crm_evals.report import append_history, failures, scores

LAB_DIR = Path(__file__).resolve().parents[2]
SUITES = ("rag", "summaries", "agent")


def load_rag() -> tuple:
    """Module 06's acme_crm index (run `make index` first)."""
    return load_index(RAGSettings(output_dir=RAG_LAB / "output"), "acme_crm")


def load(name: str) -> list[dict]:
    """A golden set from golden/<name>.yaml."""
    return yaml.safe_load((LAB_DIR / "golden" / f"{name}.yaml").read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Entry point. Exit code 1 when the quality gate fails."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)-7s %(message)s")
    parser = argparse.ArgumentParser(prog="crm-evals", description="Evaluate the CRM Copilot (module 08).")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run eval suites")
    run.add_argument("--suite", choices=[*SUITES, "all"], default="all")
    run.add_argument("--label", default="baseline", help="what changed in this run, for the history")
    run.add_argument("--k", type=int, default=4, help="RAG: chunks per question")
    run.add_argument("--mode", default="hybrid", choices=("keyword", "vector", "hybrid"), help="RAG retrieval mode")
    args = parser.parse_args(argv)

    meter = Meter()
    llm_settings = LLMSettings()
    llm = meter.attach(LLM(llm_settings))
    judge_model = os.environ.get("EVAL_JUDGE_MODEL", "")
    judge = meter.attach(LLM(llm_settings.model_copy(update={"model": judge_model or llm_settings.model})))
    rag_llm = meter.attach(LLM(llm_settings.model_copy(update={"prompts_dir": RAG_LAB / "prompts"})))

    wanted = SUITES if args.suite == "all" else (args.suite,)
    results: dict[str, list[dict]] = {}
    if "rag" in wanted:
        chunks, retriever = load_rag()
        results["rag"] = suites.run_rag(load("rag"), rag_llm, judge, chunks, retriever, args.k, args.mode)
    if "summaries" in wanted:
        results["summaries"] = suites.run_summaries(load("summaries"), llm, CRM(llm_settings.data_dir))
    if "agent" in wanted:
        results["agent"] = suites.run_agent(load("agent"), llm)

    out = LAB_DIR / "output"
    out.mkdir(exist_ok=True)
    (out / "last_run.json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    score = scores(results)
    print(f"{'metric':24} score")  # noqa: T201
    for name, value in sorted(score.items()):
        print(f"{name:24} {value:5.2f}")  # noqa: T201
    usage = f"{meter.calls} model calls · {meter.input_tokens} in / {meter.output_tokens} out tokens"
    print(f"\n{usage} · ${meter.cost:.3f}")  # noqa: T201
    append_history(LAB_DIR / "results.md", args.label, score, meter.cost, llm_settings.model_name)

    bad = failures(score, yaml.safe_load((LAB_DIR / "thresholds.yaml").read_text(encoding="utf-8")))
    for line in bad:
        print(f"✗ {line}")  # noqa: T201
    print("✗ quality gate FAILED" if bad else "✓ quality gate passed")  # noqa: T201
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
