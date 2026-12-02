from __future__ import annotations

import pytest

from crm_llm import cli
from tests.conftest import FakeClient, text
from tests.test_llm import GOOD


@pytest.fixture
def fake(monkeypatch):
    def install(*replies):
        client = FakeClient(*replies)
        monkeypatch.setattr("crm_llm.llm.make_client", lambda settings: client)
        return client

    return install


@pytest.mark.parametrize(
    ("argv", "reply", "expected"),
    [
        (["hello"], "Churn is customers leaving.", "Churn is customers leaving."),
        (["summary", "C0754"], GOOD, '"health": "at_risk"'),
        (["email", "C0754"], "Subject: Checking in", "Subject: Checking in"),
        (["ask", "How is Novabase?"], "Fine.", "Fine."),
        (["cost"], GOOD, "active customers: ~$"),
    ],
)
def test_commands(fake, capsys, argv, reply, expected):
    fake([text(reply)])
    assert cli.main(argv) == 0
    assert expected in capsys.readouterr().out
