"""`crm-platform` command: the simulated CRM export, the jobs and the two long-running workers."""

from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
from datetime import date

from servicekit import setup_logging

from crm_platform.config import get_settings
from crm_platform.lake import POINTER, Lake

logger = logging.getLogger(__name__)


class Stop:
    """Becomes false on SIGTERM (docker stop) or Ctrl-C, so loops can finish their current step."""

    def __init__(self) -> None:
        """Install the signal handlers."""
        self.running = True
        signal.signal(signal.SIGTERM, self._stop)
        signal.signal(signal.SIGINT, self._stop)

    def _stop(self, *_: object) -> None:
        self.running = False

    def __call__(self) -> bool:
        """True until a stop signal arrives."""
        return self.running


def status(lake: Lake) -> dict:
    """What is published, and how each run ended."""
    runs = [lake.get_json(f"runs/{d}/_run.json") for d in lake.folders("runs/")]
    return {
        "landed": lake.folders("landing/"),
        "runs": {
            r["run"]: f"{r['status']}" + (f", {r['events']} event(s)" if "events" in r else "") for r in runs if r
        },
        "published": lake.get_json(POINTER),
        "scores": len(lake.keys("serving/risk_scores/")),
    }


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-platform", description="CRM Copilot data platform (module 13).")
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export", help="the CRM drops its nightly extract for a date in landing/")
    exp.add_argument("--date", type=date.fromisoformat, required=True)
    exp.add_argument("--bad", action="store_true", help="with a broken usage file")
    one = sub.add_parser("run", help="run the pipeline for one landed date now (also re-runs a blocked one)")
    one.add_argument("--date", required=True)
    sub.add_parser("schedule", help="the scheduler: run every newly landed date, forever")
    sub.add_parser("score", help="the scorer: re-score customers from customer.updated events, forever")
    rt = sub.add_parser("retrain", help="train on the published gold and register the model in MLflow")
    rt.add_argument("--trials", type=int, help="Optuna trials (default: PLATFORM_TRIALS)")
    sub.add_parser("status", help="what landed, how each run ended, what is published")
    ls = sub.add_parser("ls", help="list the lake's keys under a prefix")
    ls.add_argument("prefix", nargs="?", default="")
    cat = sub.add_parser("cat", help="print one object of the lake")
    cat.add_argument("key")
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging("platform", settings.log_level, settings.log_format)
    lake = Lake(settings)

    if args.command == "export":
        from crm_platform.source import export

        export(settings, lake, args.date, args.bad)
    elif args.command == "run":
        from crm_platform.events import KafkaBus
        from crm_platform.pipeline import run

        record = run(settings, lake, date.fromisoformat(args.date), KafkaBus(settings))
        return 0 if record["status"] == "published" else 1
    elif args.command == "schedule":
        from crm_platform.events import KafkaBus
        from crm_platform.scheduler import loop

        loop(settings, lake, KafkaBus(settings), Stop())
    elif args.command == "score":
        from crm_platform.events import consume
        from crm_platform.scorer import beat, client, handler

        stop = Stop()

        def running() -> bool:
            beat()  # once a second, even with no events: the health check watches it
            return stop()

        logger.info("scorer: waiting for %s events", settings.topic)
        consume(settings, "scorer", handler(lake, client(settings)), running)
    elif args.command == "retrain":
        from crm_platform.retrain import retrain

        print(json.dumps(retrain(settings, lake, args.trials), indent=2))  # noqa: T201
    elif args.command == "status":
        print(json.dumps(status(lake), indent=2))  # noqa: T201
    elif args.command == "ls":
        print("\n".join(lake.keys(args.prefix)))  # noqa: T201
    elif args.command == "cat":
        sys.stdout.write(lake.s3.get_object(Bucket=lake.bucket, Key=args.key)["Body"].read().decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
