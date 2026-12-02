from __future__ import annotations

import asyncio
import json

from crm_agent import cli, crm_mcp
from crm_agent.agent import Agent
from crm_agent.workflow import follow_up
from tests.conftest import FakeClient, text, tool_use

SUMMARY = (
    '{"customer_id": "C0754", "health": "at_risk", "summary": "Low usage.",'
    ' "risks": ["33% active"], "next_action": "Call"}'
)
TASK = {"customer_id": "C0754", "title": "Call the new contact", "due_date": "2026-07-03"}


def make_agent(fake_llm, tmp_path, replies, confirm):
    return Agent(fake_llm(*replies), crm_mcp.build_server(), tmp_path / "audit.jsonl", confirm, max_steps=4)


def audit(tmp_path):
    return [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text().splitlines()]


def test_agent_reads_freely_and_asks_before_writing(fake_llm, tmp_path):
    asked = []
    replies = [
        [tool_use("get_account", {"customer_id": "C0754"})],
        [tool_use("create_task", TASK, "t2")],
        [text("Task created.")],
    ]
    agent = make_agent(fake_llm, tmp_path, replies, lambda name, args: asked.append(name) or True)
    assert asyncio.run(agent.run("Follow up Novabase")) == "Task created."
    assert asked == ["create_task"]  # the read tool did not need a yes
    assert [(e["tool"], e["decision"]) for e in audit(tmp_path)] == [
        ("get_account", "allowed"),
        ("create_task", "allowed"),
    ]


def test_declined_write_does_not_happen(fake_llm, tmp_path):
    replies = [[tool_use("create_task", TASK)], [text("OK, I did not create it.")]]
    agent = make_agent(fake_llm, tmp_path, replies, lambda name, args: False)
    asyncio.run(agent.run("Create a task"))
    assert audit(tmp_path)[0]["decision"] == "declined"
    tool_result = agent.llm.client.calls[1]["messages"][-1]["content"][0]["content"]
    assert "declined" in tool_result
    assert cli.main(["tasks"]) == 0  # still empty


def test_unknown_tools_are_blocked_and_steps_are_limited(fake_llm, tmp_path):
    replies = [[tool_use("delete_customer", {"customer_id": "C0754"})]] * 4
    agent = make_agent(fake_llm, tmp_path, replies, lambda name, args: True)
    assert asyncio.run(agent.run("Delete Novabase")).startswith("Stopped after 4 steps")
    assert {e["decision"] for e in audit(tmp_path)} == {"blocked"}


def test_workflow_proposes_one_task_and_respects_the_human(fake_llm):
    draft = '{"title": "Call the new contact", "due_date": "2026-07-03"}'
    summary, outcome = follow_up(fake_llm([text(SUMMARY)], [text(draft)]), "C0754", lambda n, a: True)
    assert summary.health == "at_risk" and outcome.startswith("Created T001")
    _, outcome = follow_up(fake_llm([text(SUMMARY)], [text(draft)]), "C0754", lambda n, a: False)
    assert outcome == "Task not created: declined."
    healthy = SUMMARY.replace("at_risk", "healthy")
    assert follow_up(fake_llm([text(healthy)]), "C0754", lambda n, a: True)[1] == "Healthy: no task needed."


def test_cli(monkeypatch, capsys):
    client = FakeClient([tool_use("create_task", TASK)], [text("Done.")], [text(SUMMARY.replace("at_risk", "healthy"))])
    monkeypatch.setattr("crm_llm.llm.make_client", lambda s: client)
    assert cli.main(["audit"]) == 0 and "(empty)" in capsys.readouterr().out
    assert cli.main(["run", "Create a task for Novabase", "--yes"]) == 0
    assert "Done." in capsys.readouterr().out
    assert cli.main(["tasks"]) == 0 and "T001 C0754" in capsys.readouterr().out
    assert cli.main(["audit"]) == 0 and "allowed  create_task" in capsys.readouterr().out
    assert cli.main(["workflow", "C0754"]) == 0 and "no task needed" in capsys.readouterr().out
