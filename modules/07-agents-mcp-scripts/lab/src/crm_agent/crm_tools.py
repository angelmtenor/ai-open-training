"""The CRM tools: plain Python functions with type hints and docstrings.

The MCP server publishes them, and the agent reads the same definitions. The docstring IS the
description the model reads, so write it for the model: what the tool does and when to use it.
Read tools only look. Write tools change something, so the agent asks before running them.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from crm_llm.config import Settings as LLMSettings
from crm_llm.crm import CRM

from crm_agent.config import get_settings


@lru_cache
def crm() -> CRM:
    """The read-only CRM data from module 05, loaded once."""
    return CRM(LLMSettings().data_dir)


def _store(name: str) -> Path:
    out = get_settings().output_dir
    out.mkdir(parents=True, exist_ok=True)
    return out / name


def _load_tasks() -> list[dict]:
    path = _store("tasks.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


# ── Read tools ───────────────────────────────────────────────────────────────


def search_customers(query: str) -> str:
    """Find active customers by part of their company name. Returns id, name and plan as JSON."""
    return json.dumps(crm().find(query))


def get_account(customer_id: str) -> str:
    """Account brief for one customer id (like C0754): plan, usage, tickets, NPS, recent interactions."""
    try:
        return crm().brief(customer_id)
    except KeyError as err:
        return f"Error: {err}"


def list_tasks(customer_id: str) -> str:
    """Open follow-up tasks for one customer id, as JSON."""
    return json.dumps([t for t in _load_tasks() if t["customer_id"] == customer_id])


# ── Write tools ──────────────────────────────────────────────────────────────


def create_task(customer_id: str, title: str, due_date: str) -> str:
    """Create a follow-up task for the account manager (due_date: YYYY-MM-DD). Check list_tasks first."""
    if not crm().is_active(customer_id):
        return f"Error: {customer_id} is not an active customer"
    try:
        date.fromisoformat(due_date)
    except ValueError:
        return f"Error: due_date must be YYYY-MM-DD, got {due_date!r}"
    tasks = _load_tasks()
    task = {"id": f"T{len(tasks) + 1:03d}", "customer_id": customer_id, "title": title, "due_date": due_date}
    _store("tasks.json").write_text(json.dumps([*tasks, task], indent=1), encoding="utf-8")
    return f"Created {task['id']}: {title} (due {due_date})"


def add_note(customer_id: str, text: str) -> str:
    """Add a note to a customer's history, for example a summary of a call."""
    if not crm().is_active(customer_id):
        return f"Error: {customer_id} is not an active customer"
    note = {"customer_id": customer_id, "at": datetime.now().isoformat(timespec="seconds"), "text": text}
    with _store("notes.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(note) + "\n")
    return f"Note added to {customer_id}"


READ_TOOLS = [search_customers, get_account, list_tasks]
WRITE_TOOLS = [create_task, add_note]
