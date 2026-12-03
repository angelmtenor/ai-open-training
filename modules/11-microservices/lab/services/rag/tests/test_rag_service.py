"""Search, cited answers through the gateway, and the fallback when the gateway is down."""

import json
import zlib

import httpx
import numpy as np
import pytest
from crm_rag.rag import build_index
from crm_rag.search import tokenize
from fastapi.testclient import TestClient
from servicekit import ServiceClient

from rag_service import cli
from rag_service.app import create_app
from rag_service.config import Settings


def fake_embed(texts):
    """Bag of words hashed into 64 dimensions: crude, deterministic, instant (as in module 06's tests)."""
    out = np.zeros((len(texts), 64))
    for row, text in enumerate(texts):
        for word in tokenize(text):
            out[row, zlib.crc32(word.encode()) % 64] += 1
    return out + 1e-6


@pytest.fixture(scope="module")
def settings(tmp_path_factory):
    s = Settings(output_dir=tmp_path_factory.mktemp("indexes"), scenarios=["acme_crm", "course_docs"])
    build_index(s.index_settings(), "acme_crm", fake_embed)  # course_docs stays unindexed on purpose
    return s


def gateway(handler, seen=None):
    def recording(request):
        if seen is not None:
            seen.append(request)
        return handler(request)

    return ServiceClient("llm-gateway", "http://gw", 5, backoff=0, transport=httpx.MockTransport(recording))


def answer_with(text):
    return lambda r: httpx.Response(200, json={"content": [{"type": "text", "text": text}]})


def refused(request):
    raise httpx.ConnectError("refused")


def test_search(settings):
    with TestClient(create_app(settings, gateway(refused), fake_embed)) as c:
        r = c.post("/search", json={"query": "refund money back", "k": 3, "mode": "keyword"})
    assert r.status_code == 200
    hits = r.json()["hits"]
    assert [h["rank"] for h in hits] == [1, 2, 3]
    assert all(h["source"] and h["text"] for h in hits)


def test_ask_cites_through_the_gateway(settings):
    seen = []
    with TestClient(create_app(settings, gateway(answer_with("Ask within 30 days [1]."), seen), fake_embed)) as c:
        r = c.post("/ask", json={"question": "How do I get a refund?"}, headers={"X-Request-ID": "q-1"})
    body = r.json()
    assert body["answer"] == "Ask within 30 days [1]."
    assert body["degraded"] is None
    assert len(body["sources"]) == 4
    sent = json.loads(seen[0].content)
    assert sent["model"] == "default"
    assert "[1] (" in sent["messages"][0]["content"]  # module 06's numbered sources
    assert seen[0].headers["x-request-id"] == "q-1"


def test_ask_falls_back_to_sources(settings):
    with TestClient(create_app(settings, gateway(refused), fake_embed)) as c:
        r = c.post("/ask", json={"question": "How do I get a refund?"})
    body = r.json()
    assert r.status_code == 200
    assert body["answer"] is None
    assert "connection refused" in body["degraded"]
    assert body["sources"]


def test_unknown_or_unindexed_scenario_is_404(settings):
    with TestClient(create_app(settings, gateway(refused), fake_embed)) as c:
        assert c.post("/search", json={"scenario": "course_docs", "query": "module 04"}).status_code == 404
        assert c.post("/search", json={"scenario": "Bad-Name", "query": "x y"}).status_code == 422


def test_probes(settings, tmp_path):
    with TestClient(create_app(settings, gateway(refused), fake_embed)) as c:
        assert c.get("/healthz").json() == {"status": "ok"}
        assert c.get("/readyz").json() == {"status": "ready", "scenarios": ["acme_crm"]}
    with TestClient(create_app(Settings(output_dir=tmp_path), gateway(refused), fake_embed)) as c:
        assert c.get("/readyz").status_code == 503


def test_cli(monkeypatch, tmp_path):
    seen, calls = [], []
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("rag_service.app.make_embedder", lambda settings: fake_embed)
    monkeypatch.setattr("rag_service.vectors.build_index", lambda s, scenario, e: seen.append((s.output_dir, scenario)))
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.append(kw))
    monkeypatch.setenv("RAG_OUTPUT_DIR", str(tmp_path))
    cli.get_settings.cache_clear()
    try:
        assert cli.main(["index", "--scenario", "course_docs"]) == 0
        (tmp_path / "acme_crm").mkdir()
        (tmp_path / "acme_crm" / "chunks.json").write_text("[]")
        assert cli.main(["index", "--scenario", "acme_crm", "--if-missing"]) == 0  # exists: skipped
        assert cli.main(["serve"]) == 0
    finally:
        cli.get_settings.cache_clear()
    assert seen == [(tmp_path, "course_docs")]
    assert calls[0]["port"] == 8102


def test_qdrant_store_round_trip():
    from qdrant_client import QdrantClient

    from rag_service.vectors import QdrantStore, index_exists, read_index, write_index

    store = QdrantStore(QdrantClient(location=":memory:"))
    s = Settings(qdrant_url=":memory:").index_settings()
    assert not index_exists(s, store, "acme_crm")
    n = write_index(s, store, "acme_crm", fake_embed)
    assert index_exists(s, store, "acme_crm")
    chunks, retriever = read_index(s, store, "acme_crm", fake_embed)
    assert len(chunks) == n
    for mode in ("keyword", "vector", "hybrid"):
        top = retriever.top("refund money back cancellation", 3, mode)
        assert len(top) == 3
    write_index(s, store, "acme_crm", fake_embed)  # again: the collection is replaced, not appended
    assert len(read_index(s, store, "acme_crm", fake_embed)[0]) == n


def test_service_on_qdrant():
    from qdrant_client import QdrantClient

    from rag_service.vectors import QdrantStore, write_index

    store = QdrantStore(QdrantClient(location=":memory:"))
    settings = Settings(qdrant_url=":memory:", scenarios=["acme_crm"])
    write_index(settings.index_settings(), store, "acme_crm", fake_embed)
    with TestClient(create_app(settings, gateway(refused), fake_embed, store)) as c:
        assert c.get("/readyz").json()["scenarios"] == ["acme_crm"]
        hits = c.post("/search", json={"query": "How do I get a refund?"}).json()["hits"]
    assert len(hits) == 4


def test_make_store():
    from rag_service.app import make_store

    assert make_store(Settings()) is None
    assert make_store(Settings(qdrant_url=":memory:")) is not None
