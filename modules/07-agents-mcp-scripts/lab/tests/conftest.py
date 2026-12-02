"""A scripted LLM client and an isolated output folder for every test."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from crm_llm.config import Settings as LLMSettings
from crm_llm.llm import LLM

from crm_agent.config import Settings


def text(t: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=t)


def tool_use(name: str, args: dict, id_: str = "t1") -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", name=name, input=args, id=id_)


class FakeClient:
    def __init__(self, *replies: list) -> None:
        self.replies, self.calls, self.messages = list(replies), [], self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        content = self.replies.pop(0)
        stop = "tool_use" if any(b.type == "tool_use" for b in content) else "end_turn"
        usage = SimpleNamespace(input_tokens=10, output_tokens=5)
        return SimpleNamespace(content=content, stop_reason=stop, usage=usage)


@pytest.fixture(autouse=True)
def isolated_output(tmp_path, monkeypatch):
    settings = Settings(output_dir=tmp_path / "out")
    monkeypatch.setattr("crm_agent.crm_tools.get_settings", lambda: settings)
    monkeypatch.setattr("crm_agent.cli.get_settings", lambda: settings)
    return settings


@pytest.fixture
def fake_llm():
    return lambda *replies: LLM(LLMSettings(model="claude-opus-5-5"), FakeClient(*replies))
