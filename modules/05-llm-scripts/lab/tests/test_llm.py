from __future__ import annotations

import pytest

from crm_llm.assistant import ask_with_tools, run_tool
from crm_llm.cli import AccountSummary, summarise
from crm_llm.config import Settings
from crm_llm.crm import CRM
from crm_llm.llm import Answer, make_client
from tests.conftest import text, tool_use

GOOD = (
    '{"customer_id": "C0754", "health": "at_risk", "summary": "Low usage.",'
    ' "risks": ["33% seats active"], "next_action": "Book an adoption session"}'
)


@pytest.fixture(scope="module")
def crm() -> CRM:
    return CRM(Settings().data_dir)


def test_answer_cost_uses_the_price_table():
    a = Answer("hi", "claude-opus-5-5", 1_000_000, 100_000, 1.0)
    assert a.cost == pytest.approx(4.0 + 2.0)
    assert Answer("hi", "qwen3:4b", 1_000_000, 0, 1.0).cost == 0.0
    assert "1000000 in" in a.stats()


def test_ask_returns_text_and_usage(fake_llm):
    llm = fake_llm([text("Churn is when customers leave.")])
    answer = llm.ask("What is churn?", system="Be brief.")
    assert answer.text == "Churn is when customers leave."
    assert (answer.input_tokens, answer.output_tokens) == (1000, 200)
    call = llm.client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["system"] == "Be brief."
    assert "tools" not in call


def test_ask_json_retries_once_after_invalid_json(fake_llm):
    llm = fake_llm([text('{"customer_id": "C0754", "health": "terrible"}')], [text("```json\n" + GOOD + "\n```")])
    summary, _ = llm.ask_json("Summarise", AccountSummary)
    assert summary.health == "at_risk"
    retry = llm.client.calls[1]["messages"]
    assert "not valid" in retry[-1]["content"]  # the model saw its own error
    assert len(retry) == 3


def test_ask_json_gives_up_after_the_retries(fake_llm):
    llm = fake_llm([text("no json here")], [text("still nothing")])
    with pytest.raises(ValueError, match="no valid AccountSummary"):
        llm.ask_json("Summarise", AccountSummary)


def test_crm_brief_find_and_the_as_of_date(crm):
    brief = crm.brief("C0754")
    assert "Novabase Analytics" in brief
    assert "of seats active" in brief
    assert "2026-07" not in brief  # nothing after the as-of date
    assert crm.find("novabase")[0]["customer_id"].startswith("C")
    with pytest.raises(KeyError):
        crm.brief("C9999")


def test_summarise_sends_the_brief_in_the_prompt(fake_llm, crm):
    llm = fake_llm([text(GOOD)])
    summary, answer = summarise(llm, crm, "C0754")
    assert summary.next_action.startswith("Book")
    assert "Novabase Analytics" in llm.client.calls[0]["messages"][-1]["content"]
    assert answer.cost > 0


def test_tool_loop_runs_tools_and_returns_the_final_answer(fake_llm, crm):
    llm = fake_llm(
        [tool_use("find_customers", {"query": "Novabase"})],
        [tool_use("get_account", {"customer_id": "C0754"}, "t2")],
        [text("Novabase Analytics is at risk.")],
    )
    assert ask_with_tools(llm, crm, "How is Novabase doing?") == "Novabase Analytics is at risk."
    last = llm.client.calls[2]["messages"]
    assert last[-1]["content"][0]["tool_use_id"] == "t2"
    assert "Novabase Analytics" in last[-1]["content"][0]["content"]
    assert llm.client.calls[0]["tools"]


def test_tool_errors_go_back_to_the_model(crm, fake_llm):
    assert run_tool(crm, "get_account", {"customer_id": "C9999"}).startswith("Error")
    assert run_tool(crm, "delete_everything", {}) == "Unknown tool: delete_everything"
    llm = fake_llm(*[[tool_use("find_customers", {"query": "x"})]] * 2)
    assert ask_with_tools(llm, crm, "loop forever", max_turns=2).startswith("Stopped")


def test_make_client_points_at_ollama_or_claude(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    assert "11434" in str(make_client(Settings(provider="ollama")).base_url)
    assert "anthropic.com" in str(make_client(Settings(provider="claude")).base_url)
