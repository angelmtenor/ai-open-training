"""rag: `POST /search` (chunks only, no LLM) and `POST /ask` (a cited answer through llm-gateway).

Retrieval is module 06's code, imported. What is new is the boundary: the answer comes from
llm-gateway over HTTP, and when the gateway fails, `/ask` still returns the matching chunks
(module 09's fallback) instead of an error.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from string import Template
from typing import Annotated, Literal

from crm_rag.chunking import Chunk
from crm_rag.rag import NO_ANSWER
from crm_rag.search import Embedder, fastembed_embedder
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from servicekit import CallFailed, RequestIdMiddleware, ServiceClient

from rag_service import __version__
from rag_service.config import Settings, get_settings
from rag_service.vectors import QdrantStore, Retriever, index_exists, read_index

logger = logging.getLogger(__name__)
Mode = Literal["keyword", "vector", "hybrid"]
Scenario = Annotated[str, Field(pattern=r"^[a-z_]+$", examples=["acme_crm"])]


class SearchRequest(BaseModel):
    """A search over one scenario."""

    scenario: Scenario = "acme_crm"
    query: str = Field(min_length=2, max_length=500, examples=["How do I get my money back?"])
    k: int = Field(default=4, ge=1, le=10)
    mode: Mode = "hybrid"


class Hit(BaseModel):
    """One retrieved chunk."""

    rank: int
    source: str = Field(description="The document, relative to the scenario's folder")
    section: str
    text: str


class SearchResult(BaseModel):
    """The chunks, best first."""

    scenario: str
    hits: list[Hit]


class AskRequest(BaseModel):
    """A question about one scenario's documents."""

    scenario: Scenario = "acme_crm"
    question: str = Field(min_length=2, max_length=500, examples=["How do I get my money back?"])
    k: int = Field(default=4, ge=1, le=10)


class AskResult(BaseModel):
    """A cited answer, or, if the LLM is unavailable, the sources alone."""

    scenario: str
    answer: str | None = Field(description="Cites the sources as [1], [2]…; null when the LLM gateway failed")
    sources: list[Hit]
    degraded: str | None = Field(default=None, description="What went wrong, when answer is null")


def make_embedder(settings: Settings) -> Embedder:
    """The embedding model of module 06, from the cache the index job filled."""
    s = settings.index_settings()
    return fastembed_embedder(s.embedding_model, s.cache_dir, s.embedding_threads)


def make_store(settings: Settings) -> QdrantStore | None:
    """Qdrant if RAG_QDRANT_URL is set (":memory:" works too, for tests), else None: the files."""
    if not settings.qdrant_url:
        return None
    from qdrant_client import QdrantClient

    return QdrantStore(QdrantClient(location=settings.qdrant_url))


class Indexes:
    """The indexes this service serves, loaded once and kept in memory."""

    def __init__(self, settings: Settings, embed: Embedder | None = None, store: QdrantStore | None = None) -> None:
        """Nothing is loaded yet; `load()` does it at startup."""
        self.settings, self.embed, self.store = settings, embed, store
        self.loaded: dict[str, tuple[list[Chunk], Retriever]] = {}
        self._lock = threading.Lock()

    def load(self) -> None:
        """Load every scenario that has an index. A missing one is skipped, with a warning."""
        index_settings = self.settings.index_settings()
        for scenario in self.settings.scenarios:
            if not index_exists(index_settings, self.store, scenario):
                logger.warning("no index for %s: run the index job", scenario)
                continue
            self.embed = self.embed or make_embedder(self.settings)
            self.loaded[scenario] = read_index(index_settings, self.store, scenario, self.embed)
            logger.info("index %s: %d chunks", scenario, len(self.loaded[scenario][0]))

    def search(self, scenario: str, query: str, k: int, mode: Mode = "hybrid") -> list[Hit]:
        """The k best chunks of one scenario, or 404 if it is not served."""
        if scenario not in self.loaded:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no index for scenario {scenario!r}")
        chunks, retriever = self.loaded[scenario]
        with self._lock:  # one search at a time: the embedding model is not shared across threads
            top = retriever.top(query, k, mode)
        return [
            Hit(rank=n, source=chunks[i].source, section=chunks[i].section, text=chunks[i].text)
            for n, (i, _) in enumerate(top, 1)
        ]


def answer_prompt(template: Template, question: str, hits: list[Hit]) -> str:
    """Module 06's prompt: answer only from the numbered sources, cite them, or say you don't know."""
    sources = "\n\n".join(f"[{h.rank}] ({h.source})\n{h.text}" for h in hits)
    return template.substitute(sources=sources, question=question, no_answer=NO_ANSWER)


def create_app(
    settings: Settings | None = None,
    gateway: ServiceClient | None = None,
    embed: Embedder | None = None,
    store: QdrantStore | None = None,
) -> FastAPI:
    """Build the app. Tests pass a fake embedder, an in-memory store and a gateway on a fake transport."""
    settings = settings or get_settings()
    indexes = Indexes(settings, embed, store or make_store(settings))
    template = Template(settings.prompt_path.read_text(encoding="utf-8"))
    llm = gateway or ServiceClient(
        "llm-gateway", settings.gateway_url, settings.gateway_timeout, retries=1, caller="rag"
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        indexes.load()
        yield
        llm.close()

    app = FastAPI(title="rag", version=__version__, summary="Search and cited answers.", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/healthz", tags=["probes"])
    def healthz() -> dict[str, str]:
        """Liveness: the process answers."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["probes"], responses={503: {"description": "No index loaded"}})
    def readyz() -> JSONResponse:
        """Readiness: at least one scenario index is loaded."""
        if not indexes.loaded:
            return JSONResponse({"status": "not ready", "reason": "no index: run the index job"}, status_code=503)
        return JSONResponse({"status": "ready", "scenarios": sorted(indexes.loaded)})

    @app.post("/search", tags=["rag"], responses={404: {"description": "Scenario not indexed"}})
    def search(req: SearchRequest) -> SearchResult:
        """Retrieve the best chunks. No LLM: fast, free, and what MCP tools use."""
        return SearchResult(scenario=req.scenario, hits=indexes.search(req.scenario, req.query, req.k, req.mode))

    @app.post("/ask", tags=["rag"], responses={404: {"description": "Scenario not indexed"}})
    def ask(req: AskRequest) -> AskResult:
        """Retrieve, then ask the LLM (through the gateway) to answer from those chunks only."""
        hits = indexes.search(req.scenario, req.question, req.k)
        body = {
            "model": settings.llm_model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": answer_prompt(template, req.question, hits)}],
        }
        try:
            reply = llm.post("/v1/messages", body, idempotent=False)  # each call costs tokens: no blind retries
        except CallFailed as err:
            logger.warning("answer skipped, returning sources only: %s", err)
            return AskResult(scenario=req.scenario, answer=None, sources=hits, degraded=str(err))
        text = "".join(b.get("text", "") for b in reply.get("content", []) if b.get("type") == "text").strip()
        return AskResult(scenario=req.scenario, answer=text, sources=hits)

    return app
