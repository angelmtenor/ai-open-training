"""Command-line entry point: `acme-crm --help`.

The CLI is a thin shell: it parses arguments, sets up logging, calls the library and prints.
All logic lives in the library modules, so it can be reused by a service later (module 10).
"""

from __future__ import annotations

import argparse
import logging
import platform
import sys
from pathlib import Path

from acme_crm import __version__
from acme_crm.config import get_settings
from acme_crm.health import health_score, load_customers
from acme_crm.logging import setup_logging

logger = logging.getLogger(__name__)


def cmd_info(_: argparse.Namespace) -> int:
    """Print version and runtime information."""
    settings = get_settings()
    print(f"acme-crm {__version__} · Python {platform.python_version()} · env={settings.env}")  # noqa: T201
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    """Score every customer in a CSV file, lowest score first."""
    customers = load_customers(Path(args.csv))
    scored = sorted(((health_score(c), c) for c in customers), key=lambda pair: pair[0])
    print(f"{'ID':<6} {'Customer':<20} {'Plan':<11} {'Health':>6}")  # noqa: T201
    for score, c in scored:
        print(f"{c.customer_id:<6} {c.name:<20} {c.plan:<11} {score:>6}")  # noqa: T201
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Define the commands and their arguments."""
    parser = argparse.ArgumentParser(prog="acme-crm", description="CRM Copilot tools (module 01).")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="show version and environment").set_defaults(func=cmd_info)
    health = sub.add_parser("health", help="score customers from a CSV file")
    health.add_argument("csv", help="path to a customers CSV")
    health.set_defaults(func=cmd_health)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    settings = get_settings()
    setup_logging(settings.log_level, settings.log_format)
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        logger.error("File not found: %s", exc.filename)
        return 2


if __name__ == "__main__":
    sys.exit(main())
