"""Where the indexes live: module 06's files (rung 2) or Qdrant, the vector database (module 12 on).

Both give the same thing back: the chunks and a retriever with `top(query, k, mode)`.
With Qdrant, the vectors and the nearest-neighbour search are in the database; keyword search
(BM25) still runs here over the chunk texts, and the two rankings are fused as in module 06.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Protocol

import numpy as np
from crm_rag.chunking import Chunk, build_chunks
from crm_rag.config import Settings as IndexSettings
from crm_rag.rag import build_index, load_index
from crm_rag.search import BM25, Embedder, rrf
from qdrant_client import QdrantClient, models

logger = logging.getLogger(__name__)
BATCH = 64


class Retriever(Protocol):
    """Anything that ranks chunks for a query."""

    def top(self, query: str, k: int, mode: str = "hybrid") -> list[tuple[int, float]]:
        """The k best chunk indexes with their scores."""
        ...


class QdrantRetriever:
    """Vector search in Qdrant, keyword search in memory, fused."""

    def __init__(self, client: QdrantClient, collection: str, texts: Sequence[str], embed: Embedder) -> None:
        """One collection per scenario; point ids are chunk positions."""
        self.client, self.collection, self.embed = client, collection, embed
        self.bm25, self.n = BM25(texts), len(texts)

    def vector_scores(self, query: str) -> np.ndarray:
        """Cosine similarity per chunk, from Qdrant. Chunks beyond the top 50 get -1."""
        hits = self.client.query_points(
            self.collection, query=self.embed([query])[0].tolist(), limit=min(self.n, 50)
        ).points
        scores = np.full(self.n, -1.0)
        for hit in hits:
            scores[int(hit.id)] = hit.score
        return scores

    def top(self, query: str, k: int, mode: str = "hybrid") -> list[tuple[int, float]]:
        """The k best chunks, keyword, vector or hybrid."""
        if mode == "keyword":
            s = self.bm25.scores(query)
        elif mode == "vector":
            s = self.vector_scores(query)
        else:
            s = rrf([self.bm25.scores(query), self.vector_scores(query)])
        return [(int(i), float(s[i])) for i in np.argsort(-s)[:k]]


class QdrantStore:
    """Chunks (as payload) and vectors, one Qdrant collection per scenario."""

    def __init__(self, client: QdrantClient) -> None:
        """Use a connected client (tests use an in-memory one)."""
        self.client = client

    def exists(self, scenario: str) -> bool:
        """Is there a collection for this scenario?"""
        return self.client.collection_exists(scenario)

    def write(self, scenario: str, chunks: list[Chunk], vectors: np.ndarray) -> None:
        """Replace the scenario's collection with these chunks."""
        if self.exists(scenario):
            self.client.delete_collection(scenario)
        self.client.create_collection(
            scenario, vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.COSINE)
        )
        for start in range(0, len(chunks), BATCH):
            points = [
                models.PointStruct(id=i, vector=vectors[i].tolist(), payload=chunks[i].to_dict())
                for i in range(start, min(start + BATCH, len(chunks)))
            ]
            self.client.upsert(scenario, points)

    def load(self, scenario: str, embed: Embedder) -> tuple[list[Chunk], QdrantRetriever]:
        """Read every chunk back (payloads only, no vectors) and build the retriever."""
        records, offset = [], None
        while True:
            page, offset = self.client.scroll(scenario, limit=256, offset=offset, with_vectors=False)
            records += page
            if offset is None:
                break
        chunks = [Chunk(**r.payload) for r in sorted(records, key=lambda r: int(r.id)) if r.payload]
        return chunks, QdrantRetriever(self.client, scenario, [c.text for c in chunks], embed)


def index_exists(settings: IndexSettings, store: QdrantStore | None, scenario: str) -> bool:
    """Has the index job run for this scenario?"""
    if store is not None:
        return store.exists(scenario)
    return (settings.index_dir(scenario) / "chunks.json").exists()


def write_index(settings: IndexSettings, store: QdrantStore | None, scenario: str, embed: Embedder) -> int:
    """The index job: chunk and embed a scenario, into files or Qdrant. Returns the number of chunks."""
    if store is None:
        return build_index(settings, scenario, embed)
    chunks = build_chunks(settings.scenarios_dir, scenario)
    store.write(scenario, chunks, embed([c.text for c in chunks]))
    logger.info("%s: %d chunks → Qdrant collection %r", scenario, len(chunks), scenario)
    return len(chunks)


def read_index(
    settings: IndexSettings, store: QdrantStore | None, scenario: str, embed: Embedder
) -> tuple[list[Chunk], Retriever]:
    """Load one scenario's chunks and retriever, from files or Qdrant."""
    if store is None:
        return load_index(settings, scenario, embed)
    return store.load(scenario, embed)
