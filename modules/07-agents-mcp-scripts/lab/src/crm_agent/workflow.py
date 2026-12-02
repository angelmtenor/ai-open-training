"""A workflow: the same job as the agent, but the steps are fixed in code. No autonomy.

    brief → summary (structured) → if not healthy: draft ONE task → human confirms → create it

Predictable, cheap (two model calls), easy to test. Prefer this whenever the steps are known.
"""

from __future__ import annotations

from crm_llm.cli import AccountSummary, summarise
from crm_llm.llm import LLM
from pydantic import BaseModel

from crm_agent import crm_tools
from crm_agent.agent import Confirm


class TaskDraft(BaseModel):
    """What the model proposes; code decides whether it happens."""

    title: str
    due_date: str


def follow_up(llm: LLM, customer_id: str, confirm: Confirm) -> tuple[AccountSummary, str]:
    """Summarise one account and, if it needs attention, propose a task for a human to approve."""
    summary, _ = summarise(llm, crm_tools.crm(), customer_id)
    if summary.health == "healthy":
        return summary, "Healthy: no task needed."
    prompt = (
        f"Account summary:\n{summary.model_dump_json(indent=1)}\n\nToday is 2026-06-30. "
        "Propose ONE follow-up task for the account manager: a short imperative title and a due date within 7 days."
    )
    draft, _ = llm.ask_json(prompt, TaskDraft)
    args = {"customer_id": customer_id, "title": draft.title, "due_date": draft.due_date}
    if not confirm("create_task", args):
        return summary, "Task not created: declined."
    return summary, crm_tools.create_task(**args)
