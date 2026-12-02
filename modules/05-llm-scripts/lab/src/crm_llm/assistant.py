"""Tool calling: the model asks for data, YOUR code fetches it, the result goes back. Repeat until done.

The model never touches the CRM directly. It can only request the tools listed here, and your code
decides what each tool really does. Module 07 builds on this loop.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from crm_llm.crm import CRM
from crm_llm.llm import LLM, text_of

logger = logging.getLogger(__name__)

TOOLS = [
    {
        "name": "find_customers",
        "description": "Search active customers by (part of) their company name. Returns id, name and plan.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Part of the company name"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_account",
        "description": "Account brief for one customer id: plan, usage, tickets, NPS, recent interactions.",
        "input_schema": {
            "type": "object",
            "properties": {"customer_id": {"type": "string", "description": "For example C0754"}},
            "required": ["customer_id"],
        },
    },
]


def run_tool(crm: CRM, name: str, args: dict[str, Any]) -> str:
    """Execute one tool call. Errors go back to the model as text, so it can recover."""
    try:
        if name == "find_customers":
            return json.dumps(crm.find(args["query"]))
        if name == "get_account":
            return crm.brief(args["customer_id"])
        return f"Unknown tool: {name}"
    except (KeyError, TypeError) as err:
        return f"Error: {err}"


def ask_with_tools(llm: LLM, crm: CRM, question: str, max_turns: int = 6) -> str:
    """The tool loop, written out in full so you can see every step."""
    system = llm.prompt("assistant")
    messages: list[dict] = [{"role": "user", "content": question}]
    for _ in range(max_turns):
        reply = llm.create(messages, system, TOOLS)
        if reply.stop_reason != "tool_use":
            return text_of(reply)
        messages.append({"role": "assistant", "content": reply.content})
        results = []
        for block in reply.content:
            if block.type == "tool_use":
                logger.info("tool call: %s(%s)", block.name, json.dumps(block.input))
                results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": run_tool(crm, block.name, block.input)}
                )
        messages.append({"role": "user", "content": results})  # all results in ONE message
    return "Stopped: too many tool calls without an answer."
