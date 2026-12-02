"""The CRM tools as an MCP server: any MCP client (Claude Code, Claude Desktop, Open WebUI, your agent) can use them.

crm-mcp            # stdio: the client starts this process and talks through stdin/stdout
crm-mcp --http     # streamable HTTP on http://127.0.0.1:8001/mcp, for web clients
"""

from __future__ import annotations

import argparse

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from crm_agent.crm_tools import READ_TOOLS, WRITE_TOOLS


def build_server() -> MCPServer:
    """Register every tool, marked read-only or not, so clients know which ones change data."""
    server = MCPServer("acme-crm", instructions="Acme Cloud CRM: look up customers and create follow-up tasks.")
    for fn in READ_TOOLS:
        server.add_tool(fn, annotations=ToolAnnotations(read_only_hint=True))
    for fn in WRITE_TOOLS:
        server.add_tool(fn, annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False))
    return server


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-mcp")
    parser.add_argument("--http", action="store_true", help="serve over HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to accept other machines or containers")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    server = build_server()
    if args.http:
        server.run("streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
