"""`crm-agent` command: workflow, run, tasks, audit."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from crm_llm.config import Settings as LLMSettings
from crm_llm.llm import LLM

from crm_agent import crm_mcp
from crm_agent.agent import Agent, ask_human
from crm_agent.config import get_settings
from crm_agent.workflow import follow_up


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-agent", description="Workflow vs agent for the CRM Copilot (module 07).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("workflow", help="fixed steps: summarise, propose a task, confirm").add_argument("customer_id")
    run = sub.add_parser("run", help="let the agent decide the steps")
    run.add_argument("task")
    run.add_argument("--yes", action="store_true", help="approve every write (only for demos and tests)")
    sub.add_parser("tasks", help="list created tasks")
    sub.add_parser("audit", help="show the audit log of tool calls")
    args = parser.parse_args(argv)
    settings = get_settings()
    confirm = (lambda name, a: True) if getattr(args, "yes", False) else ask_human

    if args.command == "workflow":
        summary, outcome = follow_up(LLM(LLMSettings()), args.customer_id, confirm)
        print(f"{summary.customer_id}: {summary.health} · {summary.summary}\n→ {outcome}")  # noqa: T201
    elif args.command == "run":
        agent = Agent(LLM(LLMSettings()), crm_mcp.build_server(), settings.output_dir / "audit.jsonl", confirm)
        agent.max_steps = settings.max_steps
        print(asyncio.run(agent.run(args.task)))  # noqa: T201
    else:
        path = settings.output_dir / ("tasks.json" if args.command == "tasks" else "audit.jsonl")
        if not path.exists():
            print("(empty)")  # noqa: T201
        elif args.command == "tasks":
            for t in json.loads(path.read_text(encoding="utf-8")):
                print(f"{t['id']} {t['customer_id']} due {t['due_date']}: {t['title']}")  # noqa: T201
        else:
            for line in path.read_text(encoding="utf-8").splitlines():
                e = json.loads(line)
                print(f"{e['at']} {e['decision']:8} {e['tool']}({json.dumps(e['args'])})")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
