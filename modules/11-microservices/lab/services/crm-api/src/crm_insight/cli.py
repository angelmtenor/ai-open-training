"""`crm-insight` command: crm-api v2. `seed` and `openapi` as in module 10, `serve` runs version 2."""

from __future__ import annotations

import argparse
import json
import sys

from servicekit import setup_logging

from crm_insight.config import get_settings


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-insight", description="crm-api, version 2 (module 11).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="load the latest module 03 gold snapshot into the database (module 10's job)")
    sub.add_parser("serve", help="run the HTTP service")
    sub.add_parser("openapi", help="print the OpenAPI document")
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging("crm-api", settings.log_level, settings.log_format)
    if args.command == "seed":
        from crm_api.seed import seed

        seed(settings.scenario_dir, settings.db_target)
        return 0

    from crm_insight.app import create_app

    if args.command == "openapi":
        print(json.dumps(create_app(settings).openapi(), indent=2))  # noqa: T201
        return 0

    import uvicorn

    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, access_log=False, log_config=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
