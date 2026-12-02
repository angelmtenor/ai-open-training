"""An agent: the model decides which tool to call next, in a loop, until the task is done.

Guardrails, all in code (a prompt is not a guardrail):
- an allow-list: only the tools the MCP server publishes exist;
- confirmation: any tool that is not read-only needs a yes from a human first;
- a step limit: at most `max_steps` model calls;
- an audit log: every tool call, with its arguments, decision and result, goes to audit.jsonl.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from crm_llm.llm import LLM, text_of
from mcp.server.mcpserver import MCPServer

Confirm = Callable[[str, dict], bool]

SYSTEM = """You are the CRM Copilot agent of Acme Cloud. Complete the account manager's task using the tools.
Look data up before acting, never invent customer ids, and keep the final answer to a few lines.
Today is 2026-06-30."""


def ask_human(name: str, args: dict) -> bool:
    """Default confirmation: ask in the terminal."""
    return input(f"\nThe agent wants to run {name}({json.dumps(args)}). Allow? [y/N] ").strip().lower() == "y"


class Agent:
    """A tool loop over any MCP server's tools."""

    def __init__(
        self, llm: LLM, server: MCPServer, audit: Path, confirm: Confirm = ask_human, max_steps: int = 8
    ) -> None:
        """The server provides the tools; confirm decides on writes."""
        self.llm, self.server, self.audit, self.confirm, self.max_steps = llm, server, audit, confirm, max_steps

    async def run(self, task: str) -> str:
        """Work on the task until the model answers or the step limit is hit."""
        listed = await self.server.list_tools()
        tools = [{"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in listed]
        read_only = {t.name for t in listed if t.annotations and t.annotations.read_only_hint}
        messages: list[dict] = [{"role": "user", "content": task}]
        for _ in range(self.max_steps):
            reply = self.llm.create(messages, SYSTEM, tools)
            if reply.stop_reason != "tool_use":
                return text_of(reply)
            messages.append({"role": "assistant", "content": reply.content})
            results = []
            for block in reply.content:
                if block.type == "tool_use":
                    output = await self._call(block.name, block.input, read_only)
                    results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
            messages.append({"role": "user", "content": results})
        return f"Stopped after {self.max_steps} steps without finishing. Check the audit log."

    async def _call(self, name: str, args: dict[str, Any], read_only: set[str]) -> str:
        if name not in {t.name for t in await self.server.list_tools()}:
            decision, output = "blocked", f"Error: tool {name!r} does not exist"
        elif name not in read_only and not self.confirm(name, args):
            decision, output = "declined", "The user declined this action. Do not retry it; tell the user instead."
        else:
            result = await self.server.call_tool(name, args)
            decision = "allowed"
            output = "\n".join(getattr(c, "text", "") for c in getattr(result, "content", []))
        self.audit.parent.mkdir(parents=True, exist_ok=True)
        with self.audit.open("a", encoding="utf-8") as f:
            entry = {"at": datetime.now().isoformat(timespec="seconds"), "tool": name, "args": args}
            f.write(json.dumps(entry | {"decision": decision, "result": output[:300]}) + "\n")
        return output
