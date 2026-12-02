"""Index, retrieve, answer. The whole RAG pipeline of this module."""

from __future__ import annotations

import json
import logging

import numpy as np
from crm_llm.config import Settings as LLMSettings
from crm_llm.llm import LLM, Answer

from crm_rag.chunking import Chunk, build_chunks
from crm_rag.config import LAB_DIR, Settings
from crm_rag.search import Embedder, Retriever, fastembed_embedder

logger = logging.getLogger(__name__)
NO_ANSWER = "I don't know based on the documents."


def build_index(settings: Settings, scenario: str, embed: Embedder | None = None) -> int:
    """Chunk the corpus, embed every chunk, save both. Returns the number of chunks."""
    chunks = build_chunks(settings.scenarios_dir, scenario)
    embed = embed or fastembed_embedder(settings.embedding_model, settings.cache_dir, settings.embedding_threads)
    vectors = embed([c.text for c in chunks])
    out = settings.index_dir(scenario)
    out.mkdir(parents=True, exist_ok=True)
    (out / "chunks.json").write_text(json.dumps([c.to_dict() for c in chunks], indent=1), encoding="utf-8")
    np.save(out / "vectors.npy", vectors)
    logger.info("%s: %d chunks from %d documents → %s", scenario, len(chunks), len({c.source for c in chunks}), out)
    return len(chunks)


def load_index(settings: Settings, scenario: str, embed: Embedder | None = None) -> tuple[list[Chunk], Retriever]:
    """Load the chunks and vectors written by build_index."""
    folder = settings.index_dir(scenario)
    if not (folder / "chunks.json").exists():
        raise FileNotFoundError(f"no index for {scenario!r}: run `make index S={scenario}` first")
    chunks = [Chunk(**c) for c in json.loads((folder / "chunks.json").read_text(encoding="utf-8"))]
    embed = embed or fastembed_embedder(settings.embedding_model, settings.cache_dir, settings.embedding_threads)
    return chunks, Retriever([c.text for c in chunks], np.load(folder / "vectors.npy"), embed)


def sources_for(question: str, chunks: list[Chunk], retriever: Retriever, k: int, mode: str = "hybrid") -> str:
    """The k best chunks, numbered [1]..[k] with their file, as the LLM will see them."""
    hits = retriever.top(question, k, mode)
    return "\n\n".join(f"[{n}] ({chunks[i].source})\n{chunks[i].text}" for n, (i, _) in enumerate(hits, 1))


def answer(
    question: str, chunks: list[Chunk], retriever: Retriever, k: int, llm: LLM | None = None, mode: str = "hybrid"
) -> Answer:
    """Retrieve k chunks, number them, and ask the LLM to answer ONLY from them, citing [n]."""
    sources = sources_for(question, chunks, retriever, k, mode)
    llm = llm or LLM(LLMSettings(prompts_dir=LAB_DIR / "prompts"))
    return llm.ask(llm.prompt("answer", sources=sources, question=question, no_answer=NO_ANSWER))
