"""A fake model that answers by looking at the prompt, so a whole eval run works without a key."""

from __future__ import annotations

import json
import zlib
from types import SimpleNamespace

import numpy as np
import pytest
from crm_rag.search import tokenize

GOOD_ANSWERS = {
    "full refund": "New customers can get a full refund within 14 days [1].",
    "yearly contract": "No, yearly contracts cannot be cancelled mid-term; give notice 30 days before renewal [1].",
    "data after": "The workspace is read-only for 30 days, then data is deleted within 60 days [1].",
    "Business plan cost": "€29 per seat per month [1].",
    "largest discount": "Up to 10% for 12 months [1].",
    "uptime": "99.95% per month [1].",
    "priority ticket": "Within 4 hours [1].",
    "API requests": "600 requests per minute [1].",
    "single sign-on": "No, Acme Guard is not available on Starter [1].",
    "hosted": "In the EU, in Frankfurt and Dublin [1].",
}
SUMMARY = {"health": "at_risk", "summary": "Low usage.", "risks": ["33% of seats active"], "next_action": "Call"}


def text(t: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=t)


def tool(name: str, args: dict) -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", name=name, input=args, id=f"t-{name}")


def agent_step(task: str, step: int) -> list:
    """Scripted agent behaviour per golden task: step = number of model calls so far."""
    plan = {
        "Do not change": [tool("get_account", {"customer_id": "C0754"})],
        "this week": [
            tool("get_account", {"customer_id": "C0754"}),
            tool("create_task", {"customer_id": "C0754", "title": "Call", "due_date": "2026-07-03"}),
        ],
        "Create a follow-up task": [
            tool("create_task", {"customer_id": "C0754", "title": "Call", "due_date": "2026-07-03"})
        ],
    }
    steps = next((v for k, v in plan.items() if k in task), [])
    return [steps[step]] if step < len(steps) else [text("Done.")]


class SmartFake:
    def __init__(self, broken: bool = False) -> None:
        self.broken, self.messages = broken, self

    def create(self, **kw):
        msgs = kw["messages"]
        first, last = msgs[0]["content"], msgs[-1]["content"]
        prompt = last if isinstance(last, str) else ""
        if kw.get("tools"):
            content = agent_step(first, sum(1 for m in msgs if m["role"] == "assistant"))
        elif "Is EVERY factual claim" in prompt:
            content = [text(json.dumps({"supported": not self.broken, "reason": "checked"}))]
        elif "Summarise this account" in prompt:
            cid = prompt.split("Customer ")[1].split(":")[0]
            content = [text(json.dumps(SUMMARY | {"customer_id": cid}))]
        else:  # a RAG answer
            hit = next((a for k, a in GOOD_ANSWERS.items() if k in prompt.split("Question:")[-1]), None)
            refusal = "I don't know based on the documents."
            content = [text("Something vague." if self.broken else (hit or refusal))]
        stop = "tool_use" if any(b.type == "tool_use" for b in content) else "end_turn"
        usage = SimpleNamespace(input_tokens=500, output_tokens=50)
        return SimpleNamespace(content=content, stop_reason=stop, usage=usage)


def fake_embed(texts):
    out = np.zeros((len(texts), 64))
    for row, t in enumerate(texts):
        for w in tokenize(t):
            out[row, zlib.crc32(w.encode()) % 64] += 1
    return out + 1e-6


@pytest.fixture
def offline(monkeypatch, tmp_path):
    """No API, no embedding model, a tiny index in tmp, and results written to tmp."""
    from crm_rag.config import Settings as RAGSettings
    from crm_rag.rag import build_index, load_index

    from crm_evals import cli

    monkeypatch.setattr("crm_rag.rag.fastembed_embedder", lambda *a, **k: fake_embed)
    rag_settings = RAGSettings(output_dir=tmp_path / "rag")
    build_index(rag_settings, "acme_crm")
    monkeypatch.setattr(cli, "load_rag", lambda: load_index(rag_settings, "acme_crm"))
    monkeypatch.setattr(cli, "LAB_DIR", tmp_path)
    for name in ("golden", "thresholds.yaml"):
        src = cli.Path(__file__).resolve().parents[1] / name
        (tmp_path / name).symlink_to(src)

    def use(broken: bool = False) -> None:
        monkeypatch.setattr("crm_llm.llm.make_client", lambda s: SmartFake(broken))

    return use
