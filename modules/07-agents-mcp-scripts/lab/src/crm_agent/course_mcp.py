"""A read-only MCP server over this course: ask your coding agent about the training.

Keyword search (BM25 from module 06) needs no embedding model, so the server starts instantly.
"""

from __future__ import annotations

import argparse
import json
from functools import lru_cache

from crm_rag.chunking import Chunk, build_chunks
from crm_rag.config import Settings as RAGSettings
from crm_rag.search import BM25
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations


@lru_cache
def _index() -> tuple[list[Chunk], BM25]:
    chunks = build_chunks(RAGSettings().scenarios_dir, "course_docs")
    return chunks, BM25([c.text for c in chunks])


def search_course(query: str, k: int = 4) -> str:
    """Search the AI Open Training course (all module READMEs). Returns the best passages, with file and section."""
    chunks, bm25 = _index()
    best = bm25.scores(query).argsort()[::-1][:k]
    passages = [{"source": chunks[i].source, "section": chunks[i].section, "text": chunks[i].text} for i in best]
    return json.dumps(passages)


def read_module(module: str) -> str:
    """The full README of one module, by number or slug: "04" or "04-ml-scripts"."""
    root = RAGSettings().scenarios_dir.parent / "modules"
    matches = sorted(root.glob(f"{module}*/README.md"))
    return matches[0].read_text(encoding="utf-8") if matches else f"Error: no module {module!r}"


def build_server() -> MCPServer:
    """Two read-only tools."""
    server = MCPServer("ai-open-training", instructions="Answer questions about the AI Open Training course.")
    for fn in (search_course, read_module):
        server.add_tool(fn, annotations=ToolAnnotations(read_only_hint=True))
    return server


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="course-mcp")
    parser.add_argument("--http", action="store_true", help="serve over HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to accept other machines or containers")
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    server = build_server()
    if args.http:
        server.run("streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
