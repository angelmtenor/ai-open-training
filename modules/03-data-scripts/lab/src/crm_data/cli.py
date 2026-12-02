"""`crm-data` command: run the pipeline step by step, or query it with SQL."""

from __future__ import annotations

import argparse
import logging
import sys

from crm_data.config import get_settings
from crm_data.gold import build_gold, connect
from crm_data.ingest import ingest
from crm_data.quality import write_report
from crm_data.scenario import load_scenario

logger = logging.getLogger("crm_data")


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
    parser = argparse.ArgumentParser(prog="crm-data", description="CRM Copilot data pipeline (module 03).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in [
        ("ingest", "bronze + silver + quarantine"),
        ("gold", "gold tables"),
        ("report", "data-quality report"),
        ("all", "the whole pipeline"),
    ]:
        sub.add_parser(name, help=text)
    sql = sub.add_parser("sql", help="run a SQL query over silver.* and gold.* views")
    sql.add_argument("query")
    args = parser.parse_args(argv)

    settings = get_settings()
    scenario = load_scenario(settings.scenario_dir)
    out = settings.output_dir
    results = None
    if args.command in ("ingest", "all"):
        results = ingest(scenario, out, settings.inbox_dir)
    if args.command in ("gold", "all"):
        logger.info("gold → %s", build_gold(out, scenario.snapshots))
    if args.command in ("report", "all"):
        logger.info("report → %s", write_report(out, results))
    if args.command == "sql":
        print(connect(out).sql(args.query))  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
