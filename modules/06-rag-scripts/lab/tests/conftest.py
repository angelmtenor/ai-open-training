"""Fakes: an embedder without a model download and an LLM client without an API key."""

from __future__ import annotations

import zlib
from types import SimpleNamespace

import numpy as np
import pytest

from crm_rag.config import Settings
from crm_rag.search import tokenize


def fake_embed(texts):
    """Bag of words hashed into 64 dimensions: crude, deterministic, instant."""
    out = np.zeros((len(texts), 64))
    for row, text in enumerate(texts):
        for word in tokenize(text):
            out[row, zlib.crc32(word.encode()) % 64] += 1
    return out + 1e-6


class FakeClient:
    def __init__(self, reply: str) -> None:
        self.reply, self.calls, self.messages = reply, [], self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.reply)],
            stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=900, output_tokens=60),
        )


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(output_dir=tmp_path / "out")


@pytest.fixture
def no_downloads(monkeypatch):
    """Every embedder in the code becomes the fake one."""
    monkeypatch.setattr("crm_rag.rag.fastembed_embedder", lambda *a, **k: fake_embed)
