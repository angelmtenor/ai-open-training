"""`rag-service` command: `index` (the job) and `serve` (the service)."""

from __future__ import annotations

import argparse
import sys

from servicekit import setup_logging

from rag_service.config import get_settings


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="rag-service", description="Search and cited answers (module 11).")
    sub = parser.add_subparsers(dest="command", required=True)
    index = sub.add_parser("index", help="the index job: chunk and embed a scenario's documents (module 06's code)")
    index.add_argument("--scenario", default="acme_crm", help="acme_crm or course_docs")
    index.add_argument("--if-missing", action="store_true", help="do nothing if the index already exists")
    sub.add_parser("serve", help="run the HTTP service")
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging("rag", settings.log_level, settings.log_format)
    if args.command == "index":
        from rag_service.app import make_embedder, make_store
        from rag_service.vectors import index_exists, write_index

        store, index_settings = make_store(settings), settings.index_settings()
        if args.if_missing and index_exists(index_settings, store, args.scenario):
            return 0
        write_index(index_settings, store, args.scenario, make_embedder(settings))
        return 0

    import uvicorn

    from rag_service.app import create_app

    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, access_log=False, log_config=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
