from __future__ import annotations

import asyncio
import json

from crm_agent import course_mcp, crm_mcp, crm_tools


def test_read_tools():
    hits = json.loads(crm_tools.search_customers("Novabase"))
    assert {"C0754", "C0722"} <= {h["customer_id"] for h in hits}
    assert "Novabase Analytics" in crm_tools.get_account("C0754")
    assert crm_tools.get_account("C9999").startswith("Error")
    assert json.loads(crm_tools.list_tasks("C0754")) == []


def test_write_tools_validate_and_persist(isolated_output):
    assert crm_tools.create_task("C9999", "x", "2026-07-03").startswith("Error")
    assert "YYYY-MM-DD" in crm_tools.create_task("C0754", "x", "next friday")
    assert crm_tools.create_task("C0754", "Call the new contact", "2026-07-03").startswith("Created T001")
    assert json.loads(crm_tools.list_tasks("C0754"))[0]["title"] == "Call the new contact"
    assert crm_tools.add_note("C0754", "Called, no answer") == "Note added to C0754"
    assert crm_tools.add_note("C9999", "x").startswith("Error")
    assert (isolated_output.output_dir / "notes.jsonl").exists()


def test_crm_mcp_publishes_tools_with_read_only_marks():
    tools = asyncio.run(crm_mcp.build_server().list_tools())
    marks = {t.name: t.annotations.read_only_hint for t in tools}
    assert marks == {
        "search_customers": True,
        "get_account": True,
        "list_tasks": True,
        "create_task": False,
        "add_note": False,
    }
    schema = next(t for t in tools if t.name == "create_task").input_schema
    assert schema["required"] == ["customer_id", "title", "due_date"]
    assert "YYYY-MM-DD" in next(t for t in tools if t.name == "create_task").description


def test_course_mcp_search_and_read():
    server = course_mcp.build_server()
    result = asyncio.run(server.call_tool("search_course", {"query": "switch provider Ollama local model"}))
    passages = json.loads(result.content[0].text)
    assert any("05-llm-scripts" in p["source"] for p in passages)
    assert course_mcp.read_module("04").startswith("# 04")
    assert course_mcp.read_module("99").startswith("Error")
