"""LLM-as-judge, for what code cannot check: is every claim supported by the sources?

A judge is a model too, so it can be wrong. Give it one narrow question, ask for a reason, and
compare its verdicts with your own labels on a sample before trusting it (challenge 1).
"""

from __future__ import annotations

from crm_llm.llm import LLM
from pydantic import BaseModel

RUBRIC = """You are grading an answer produced by a retrieval-augmented assistant.

Sources the assistant was given:
{sources}

Question: {question}
Answer: {answer}

Is EVERY factual claim in the answer supported by the sources? Ignore style and length.
A refusal ("I don't know based on the documents") counts as supported."""


class Verdict(BaseModel):
    """The judge's decision, with its reason (read the reasons: they are the error analysis)."""

    supported: bool
    reason: str


def judge_faithfulness(judge: LLM, question: str, sources: str, answer: str) -> Verdict:
    """One judge call per answer."""
    verdict, _ = judge.ask_json(RUBRIC.format(sources=sources, question=question, answer=answer), Verdict)
    return verdict
