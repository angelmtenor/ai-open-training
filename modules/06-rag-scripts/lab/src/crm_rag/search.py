"""Three ways to find the right chunks for a question.

- keyword (BM25): counts shared words, rare words weigh more. Fast, exact, misses synonyms.
- vector: compares meaning with embeddings ("money back" finds "refund"). Needs a model.
- hybrid: runs both and merges the rankings (reciprocal rank fusion). Usually the safest choice.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

Embedder = Callable[[Sequence[str]], np.ndarray]


def tokenize(text: str) -> list[str]:
    """Lowercase words and numbers."""
    return re.findall(r"[a-z0-9]+", text.lower())


class BM25:
    """The classic keyword ranking used by search engines, in 20 lines."""

    def __init__(self, texts: Sequence[str], k1: float = 1.5, b: float = 0.75) -> None:
        """Count words per chunk and in how many chunks each word appears."""
        self.docs = [Counter(tokenize(t)) for t in texts]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lengths) / len(self.docs)
        df = Counter(w for d in self.docs for w in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> np.ndarray:
        """One score per chunk: higher = more relevant."""
        out = np.zeros(len(self.docs))
        for w in set(tokenize(query)):
            if w not in self.idf:
                continue
            for i, d in enumerate(self.docs):
                if tf := d.get(w):
                    norm = tf + self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avg)
                    out[i] += self.idf[w] * tf * (self.k1 + 1) / norm
        return out


def fastembed_embedder(model: str, cache_dir: Path, threads: int = 4) -> Embedder:
    """A small local embedding model (downloaded once into cache_dir)."""
    from fastembed import TextEmbedding  # imported here: only needed for vector search

    encoder = TextEmbedding(model, cache_dir=str(cache_dir), threads=threads)
    # Small batches keep memory flat: the default (256 texts at once) can need gigabytes.
    return lambda texts: np.array(list(encoder.embed(list(texts), batch_size=16)))


def rrf(rankings: list[np.ndarray], k: int = 60) -> np.ndarray:
    """Reciprocal rank fusion: a chunk ranked high by either method ends up high."""
    fused = np.zeros(len(rankings[0]))
    for scores in rankings:
        for rank, i in enumerate(np.argsort(-scores)):
            fused[i] += 1 / (k + rank + 1)
    return fused


class Retriever:
    """Keyword, vector or hybrid search over one scenario's chunks."""

    def __init__(self, texts: Sequence[str], vectors: np.ndarray | None = None, embed: Embedder | None = None) -> None:
        """Vectors and an embedder are only needed for vector and hybrid search."""
        self.bm25 = BM25(texts)
        self.vectors, self.embed = vectors, embed

    def scores(self, query: str, mode: str = "hybrid") -> np.ndarray:
        """Relevance score per chunk."""
        keyword = self.bm25.scores(query)
        if mode == "keyword":
            return keyword
        if self.vectors is None or self.embed is None:
            raise ValueError("vector search needs vectors: run `make index` first")
        q = self.embed([query])[0]
        vector = self.vectors @ q / (np.linalg.norm(self.vectors, axis=1) * np.linalg.norm(q))  # cosine similarity
        return vector if mode == "vector" else rrf([keyword, vector])

    def top(self, query: str, k: int, mode: str = "hybrid") -> list[tuple[int, float]]:
        """The k best chunk indexes with their scores."""
        s = self.scores(query, mode)
        return [(int(i), float(s[i])) for i in np.argsort(-s)[:k]]
