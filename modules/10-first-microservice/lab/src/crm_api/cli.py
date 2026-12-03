"""`crm-api` command: `seed` fills the database, `serve` runs the service, `openapi` prints the contract."""

from __future__ import annotations

import argparse
import json
import sys

from crm_api.config import get_settings
from crm_api.logs import setup_logging


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-api", description="The CRM Copilot's domain service (module 10).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="load the latest module 03 gold snapshot into the database")
    serve = sub.add_parser("serve", help="run the HTTP service")
    serve.add_argument("--reload", action="store_true", help="restart on code changes (development only)")
    sub.add_parser("openapi", help="print the OpenAPI document")
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging(settings.log_level, settings.log_format)
    if args.command == "seed":
        from crm_api.seed import seed

        seed(settings.scenario_dir, settings.db_target)
    elif args.command == "openapi":
        from crm_api.app import create_app

        print(json.dumps(create_app(settings).openapi(), indent=2))  # noqa: T201
    else:
        import uvicorn

        uvicorn.run(
            "crm_api.app:create_app",
            factory=True,
            host=settings.host,
            port=settings.port,
            reload=args.reload,
            access_log=False,  # our middleware logs each request, as JSON
            log_config=None,  # keep our logging setup
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
