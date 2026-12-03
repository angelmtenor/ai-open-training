"""`llm-gateway serve`: run the gateway."""

from __future__ import annotations

import argparse
import sys

from servicekit import setup_logging

from llm_gateway.config import get_settings


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="llm-gateway", description="The only door to LLMs (module 11).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve", help="run the HTTP service")
    parser.parse_args(argv)

    import uvicorn

    from llm_gateway.app import create_app

    settings = get_settings()
    setup_logging("llm-gateway", settings.log_level, settings.log_format)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, access_log=False, log_config=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
