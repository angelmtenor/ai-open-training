"""Shared fixtures: the golden documents written once per test run, and the eval run once on them.

No API key and no network: the rules extractor, a fake LLM client, and the OCR model in the package.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from crm_docs.config import Settings
from crm_docs.documents import load_golden
from crm_docs.generate import generate
from crm_docs.pipeline import evaluate


@pytest.fixture(scope="session")
def settings(tmp_path_factory) -> Settings:
    return Settings(output_dir=tmp_path_factory.mktemp("output"))


@pytest.fixture(scope="session")
def golden(settings):
    return load_golden(settings.golden)


@pytest.fixture(scope="session")
def documents(settings, golden):
    generate(golden, settings.documents_dir)
    return settings.documents_dir


@pytest.fixture(scope="session")
def evaluated(settings, golden, documents):
    """(report, processed) for the rules extractor over every golden document."""
    return evaluate(settings, golden)


@pytest.fixture(scope="session")
def processed(evaluated):
    return {p.doc_id: p for p in evaluated[1]}


class FakeClient:
    """Mimics `client.messages.create`: returns the next scripted JSON reply and records every call."""

    def __init__(self, *replies: dict | str) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=800, output_tokens=120),
        )
