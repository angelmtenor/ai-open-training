from __future__ import annotations

import numpy as np
import pytest
from crm_llm.config import Settings as LLMSettings
from crm_llm.llm import LLM

from crm_rag.chunking import build_chunks, corpus_files, split_markdown
from crm_rag.config import LAB_DIR
from crm_rag.rag import NO_ANSWER, answer, build_index, load_index
from crm_rag.search import BM25, Retriever, rrf
from tests.conftest import FakeClient, fake_embed

DOC = """# Refunds and cancellation

Intro line.

## Cancelling

Monthly plans can be cancelled at any time.

```bash
rm -rf /   # code blocks are dropped
```

## Refunds

Full refund within 14 days.
"""


def test_split_markdown_keeps_title_and_section():
    chunks = split_markdown(DOC, "kb/03.md")
    title = "Refunds and cancellation"
    sections = [title, f"{title} > Cancelling", f"{title} > Refunds"]
    assert [c.section for c in chunks] == sections
    assert chunks[2].text.startswith("Refunds and cancellation > Refunds\n")
    assert all("rm -rf" not in c.text for c in chunks)
    assert chunks[1].id == "kb/03.md#1"


def test_long_sections_are_split_by_paragraph():
    long = "# T\n\n" + "\n\n".join(" ".join(["word"] * 100) for _ in range(5))
    chunks = split_markdown(long, "t.md")
    assert len(chunks) >= 2
    assert all(len(c.text.split()) <= 260 for c in chunks)


def test_both_scenarios_resolve_their_corpus(settings):
    root, files = corpus_files(settings.scenarios_dir, "acme_crm")
    assert len(files) == 15 and root.name == "acme_crm"
    _, course = corpus_files(settings.scenarios_dir, "course_docs")
    assert any(f.name == "README.md" and f.parent.name == "04-ml-scripts" for f in course)
    assert len(build_chunks(settings.scenarios_dir, "acme_crm")) > 15
    with pytest.raises(FileNotFoundError):
        corpus_files(LAB_DIR / "tests", "no-such-scenario")


def test_bm25_prefers_rare_matching_words():
    bm = BM25(["refund within 14 days", "plans and pricing", "refund refund policy and pricing"])
    scores = bm.scores("refund policy")
    assert scores.argmax() == 2
    assert scores[1] == 0


def test_rrf_rewards_chunks_ranked_high_by_either_method():
    fused = rrf([np.array([3.0, 2.0, 1.0]), np.array([0.1, 0.9, 0.5])])
    assert fused.argmax() == 1  # 2nd by keyword, 1st by vector


def test_retriever_modes():
    texts = ["refund within 14 days", "sso with microsoft", "api rate limits"]
    r = Retriever(texts, fake_embed(texts), fake_embed)
    for mode in ("keyword", "vector", "hybrid"):
        assert r.top("refund days", 1, mode)[0][0] == 0
    with pytest.raises(ValueError, match="needs vectors"):
        Retriever(texts).top("refund", 1, "vector")


def test_index_round_trip_and_cited_answer(settings, no_downloads):
    assert build_index(settings, "acme_crm") > 15
    chunks, retriever = load_index(settings, "acme_crm")
    llm = LLM(LLMSettings(prompts_dir=LAB_DIR / "prompts"), FakeClient("Within 14 days [1]."))
    result = answer("How long do I have to ask for a refund?", chunks, retriever, k=3, llm=llm)
    assert result.text == "Within 14 days [1]."
    prompt = llm.client.calls[0]["messages"][-1]["content"]
    assert "[1] (kb/" in prompt and "[3] (kb/" in prompt and "[4]" not in prompt
    assert NO_ANSWER in prompt


def test_missing_index_says_what_to_run(settings, no_downloads):
    with pytest.raises(FileNotFoundError, match="make index S=course_docs"):
        load_index(settings, "course_docs")
