"""course-mcp: search and read this course. Search goes through rag (the course_docs index)."""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from servicekit import CallFailed, ServiceClient, setup_logging

from copilot_mcp.config import Settings, get_settings


class CourseTools:
    """Two read-only tools."""

    def __init__(self, rag: ServiceClient, settings: Settings) -> None:
        """Rag for search; the course folder for whole modules."""
        self.rag, self.settings = rag, settings

    def search_course(self, query: str, k: int = 4) -> str:
        """Search the AI Open Training course (all module READMEs). Returns the best passages, with file and section."""
        try:
            result = self.rag.post("/search", {"scenario": "course_docs", "query": query, "k": min(k, 10)})
        except CallFailed as err:
            return f"Error: {err}"
        return json.dumps([{k: h[k] for k in ("source", "section", "text")} for h in result["hits"]])

    def read_module(self, module: str) -> str:
        """The full README of one module, by number or slug: "04" or "04-ml-scripts"."""
        if not module.replace("-", "").isalnum():
            return f"Error: no module {module!r}"
        matches = sorted((self.settings.course_dir / "modules").glob(f"{module}*/README.md"))
        return matches[0].read_text(encoding="utf-8") if matches else f"Error: no module {module!r}"


def build_server(settings: Settings, rag: ServiceClient | None = None) -> MCPServer:
    """The course server."""
    tools = CourseTools(rag or ServiceClient("rag", settings.rag_url, settings.timeout, caller="course-mcp"), settings)
    server = MCPServer(
        "ai-open-training",
        instructions="Answer questions about the AI Open Training course.",
    )
    for fn in (tools.search_course, tools.read_module):
        server.add_tool(fn, annotations=ToolAnnotations(read_only_hint=True))
    return server


def main() -> None:
    """Entry point: streamable HTTP on <host>:8002/mcp."""
    settings = get_settings()
    setup_logging("course-mcp", settings.log_level, settings.log_format)
    # Bound to 127.0.0.1, the SDK only accepts localhost Host headers (DNS-rebinding protection).
    # In a container it binds 0.0.0.0 so other containers can call it by service name.
    build_server(settings).run("streamable-http", host=settings.host, port=settings.course_port)
