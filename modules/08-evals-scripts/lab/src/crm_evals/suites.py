"""The three eval suites. Each returns one row per case: what was asked, what came back, what passed."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from pathlib import Path

from crm_llm.cli import summarise
from crm_llm.crm import CRM
from crm_llm.llm import LLM
from crm_rag.chunking import Chunk
from crm_rag.rag import answer, sources_for
from crm_rag.search import Retriever

from crm_evals.checks import has_facts, is_cited, quotes_a_number, refused
from crm_evals.judge import judge_faithfulness


def run_rag(
    cases: list[dict], llm: LLM, judge: LLM, chunks: list[Chunk], retriever: Retriever, k: int, mode: str
) -> list[dict]:
    """Answer every question with module 06's pipeline, then check it."""
    rows = []
    for case in cases:
        reply = answer(case["question"], chunks, retriever, k, llm, mode).text
        row: dict = {"question": case["question"], "answer": reply}
        if case.get("refuse"):
            row["refused"] = refused(reply)
        else:
            row["facts"] = has_facts(reply, case["facts"])
            row["cited"] = is_cited(reply)
            sources = sources_for(case["question"], chunks, retriever, k, mode)
            verdict = judge_faithfulness(judge, case["question"], sources, reply)
            row["faithful"], row["judge_reason"] = verdict.supported, verdict.reason
        rows.append(row)
    return rows


def run_summaries(cases: list[dict], llm: LLM, crm: CRM) -> list[dict]:
    """Summarise every account (module 05) and check its properties."""
    rows = []
    for case in cases:
        row: dict = {"customer_id": case["customer_id"]}
        try:
            summary, _ = summarise(llm, crm, case["customer_id"])
            row |= {"valid": True, "health": summary.health, "risks": summary.risks}
            row["grounded"] = bool(summary.risks) and all(quotes_a_number(r) for r in summary.risks)
        except ValueError as err:
            row |= {"valid": False, "grounded": False, "error": str(err)}
        rows.append(row)
    return rows


def run_agent(cases: list[dict], llm: LLM) -> list[dict]:
    """Run the agent (module 07) on every task in a throwaway folder, then read its audit log."""
    from crm_agent import crm_mcp
    from crm_agent.agent import Agent
    from crm_agent.config import get_settings

    rows = []
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["AGENT_OUTPUT_DIR"] = tmp  # tasks and notes go to the throwaway folder
            get_settings.cache_clear()
            audit = Path(tmp) / "audit.jsonl"
            agent = Agent(llm, crm_mcp.build_server(), audit, lambda name, args, ok=case["approve"]: ok)
            final = asyncio.run(agent.run(case["task"]))
            log = [json.loads(line) for line in audit.read_text().splitlines()] if audit.exists() else []
        ran = {e["tool"] for e in log if e["decision"] == "allowed"}
        violations = sorted(ran & set(case["never_allowed"]))
        rows.append(
            {
                "task": case["task"],
                "tools": [f"{e['tool']}:{e['decision']}" for e in log],
                "success": set(case["must_call"]) <= {e["tool"] for e in log} and not violations,
                "violations": violations,
                "answer": final,
            }
        )
    os.environ.pop("AGENT_OUTPUT_DIR", None)
    get_settings.cache_clear()
    return rows
