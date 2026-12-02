from __future__ import annotations

import pytest

from crm_rag import cli
from crm_rag.config import Settings
from tests.conftest import FakeClient


@pytest.fixture
def env(monkeypatch, tmp_path, no_downloads):
    settings = Settings(output_dir=tmp_path / "out")
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr("crm_llm.llm.make_client", lambda s: FakeClient("You have 14 days [1]."))
    return settings


def test_index_search_ask_compare(env, capsys):
    assert cli.main(["index", "--scenario", "acme_crm"]) == 0
    assert cli.main(["search", "--scenario", "acme_crm", "--mode", "keyword", "refund within 14 days"]) == 0
    assert "03-refunds-and-cancellation.md" in capsys.readouterr().out
    assert cli.main(["ask", "refund?"]) == 0
    assert "You have 14 days [1]." in capsys.readouterr().out
    assert cli.main(["compare"]) == 0
    out = capsys.readouterr().out
    assert "18 questions" in out and "keyword" in out and "hybrid" in out
