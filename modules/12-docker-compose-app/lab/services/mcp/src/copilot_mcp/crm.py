"""crm-mcp: module 07's CRM tools, now over HTTP. The data lives in crm-api; this server only calls it.

In module 07 the tools read CSV files directly. Here the same tool names call crm-api and rag, so
every rule of crm-api (validation, the database, its logs) applies to the agent too.
"""

from __future__ import annotations

import json
from datetime import date

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from servicekit import CallFailed, ClientCredentials, ServiceClient, setup_logging

from copilot_mcp.config import Settings, get_settings


class CrmTools:
    """The tools, bound to their two clients."""

    def __init__(self, crm: ServiceClient, rag: ServiceClient) -> None:
        """crm-api for customers and tasks, rag for the knowledge base."""
        self.crm, self.rag = crm, rag

    def search_customers(self, query: str) -> str:
        """Find active customers by part of their company name. Returns id, name and plan as JSON."""
        try:
            rows = self.crm.get("/customers?limit=500")
        except CallFailed as err:
            return f"Error: {err}"
        found = [
            {"customer_id": r["customer_id"], "name": r["name"], "plan": r["plan"]}
            for r in rows
            if query.lower() in r["name"].lower()
        ]
        return json.dumps(found[:20])

    def get_account(self, customer_id: str) -> str:
        """Account brief for one customer id (like C0754): plan, usage, tickets, NPS, churn risk and reasons."""
        try:
            account = self.crm.get(f"/customers/{customer_id}")
            insight = self.crm.get(f"/customers/{customer_id}/insight?summary=false")  # the risk, no LLM call
        except CallFailed as err:
            return f"Error: {err}"
        return json.dumps({**account, "churn_risk": insight["risk"], "degraded": insight["degraded"]})

    def list_tasks(self, customer_id: str) -> str:
        """Follow-up tasks of one customer id, as JSON."""
        try:
            return json.dumps(self.crm.get(f"/tasks?customer_id={customer_id}"))
        except CallFailed as err:
            return f"Error: {err}"

    def create_task(self, customer_id: str, title: str, due_date: str) -> str:
        """Create a follow-up task (due_date: YYYY-MM-DD). Ask the user to confirm first; check list_tasks."""
        try:
            date.fromisoformat(due_date)
        except ValueError:
            return f"Error: due_date must be YYYY-MM-DD, got {due_date!r}"
        body = {"customer_id": customer_id, "title": title, "due_date": due_date}
        try:
            task = self.crm.post("/tasks", body, idempotent=False)  # not idempotent: never retried blindly
        except CallFailed as err:
            return f"Error: {err}"
        return f"Created task {task['id']} for {customer_id}: {title} (due {due_date})"

    def search_knowledge_base(self, query: str) -> str:
        """Search Acme Cloud's knowledge base (policies, pricing, support). Returns passages with their source."""
        try:
            result = self.rag.post("/search", {"scenario": "acme_crm", "query": query, "k": 4})
        except CallFailed as err:
            return f"Error: {err}"
        return json.dumps([{k: h[k] for k in ("source", "section", "text")} for h in result["hits"]])


def crm_api_client(settings: Settings, transport: httpx.BaseTransport | None = None) -> ServiceClient:
    """The client for crm-api. With a token URL (module 15) it gets and sends the server's own token.

    The server calls as itself, with its own client id and secret (OAuth client credentials). A next
    step would pass on the chat user's token instead, so crm-api knows which person is asking.
    """
    creds = None
    if settings.token_url:
        creds = ClientCredentials(settings.token_url, settings.client_id, settings.client_secret, transport)
    return ServiceClient(
        "crm-api", settings.crm_api_url, settings.timeout, caller="crm-mcp", auth=creds, transport=transport
    )


def build_server(settings: Settings, crm: ServiceClient | None = None, rag: ServiceClient | None = None) -> MCPServer:
    """Register every tool, marked read-only or not, so clients know which ones change data."""
    tools = CrmTools(
        crm or crm_api_client(settings),
        rag or ServiceClient("rag", settings.rag_url, settings.timeout, caller="crm-mcp"),
    )
    server = MCPServer(
        "acme-crm",
        instructions="Acme Cloud CRM: look up customers and their churn risk, search the knowledge base, "
        "and create follow-up tasks (only after the user confirms).",
    )
    read_only = ToolAnnotations(read_only_hint=True)
    for fn in (tools.search_customers, tools.get_account, tools.list_tasks, tools.search_knowledge_base):
        server.add_tool(fn, annotations=read_only)
    server.add_tool(tools.create_task, annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False))
    return server


def main() -> None:
    """Entry point: streamable HTTP on <host>:8001/mcp."""
    settings = get_settings()
    setup_logging("crm-mcp", settings.log_level, settings.log_format)
    # Bound to 127.0.0.1, the SDK only accepts localhost Host headers (DNS-rebinding protection).
    # In a container it binds 0.0.0.0 so other containers can call it by service name.
    build_server(settings).run("streamable-http", host=settings.host, port=settings.crm_port)
