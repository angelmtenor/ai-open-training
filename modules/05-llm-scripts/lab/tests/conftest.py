"""A fake LLM client: scripted replies, no network, no API key. Tests must never call a paid API."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from crm_llm.config import Settings
from crm_llm.llm import LLM


def text(t: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=t)


def tool_use(name: str, args: dict, id_: str = "t1") -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", name=name, input=args, id=id_)


class FakeClient:
    """Mimics `client.messages.create`: returns the next scripted reply and records every call."""

    def __init__(self, *replies: list) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        content = self.replies.pop(0)
        stop = "tool_use" if any(b.type == "tool_use" for b in content) else "end_turn"
        return SimpleNamespace(
            content=content, stop_reason=stop, usage=SimpleNamespace(input_tokens=1000, output_tokens=200)
        )


@pytest.fixture
def settings() -> Settings:
    return Settings(provider="claude", model="claude-opus-5-5")


@pytest.fixture
def fake_llm(settings):
    def make(*replies: list) -> LLM:
        return LLM(settings, FakeClient(*replies))

    return make
