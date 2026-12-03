"""`prediction-service` command: `train` (the job) and `serve` (the service)."""

from __future__ import annotations

import argparse
import logging
import sys

from servicekit import setup_logging

from prediction_service.config import get_settings

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="prediction-service", description="Churn prediction service (module 11).")
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="the training job: tune and save a new model bundle (module 04's code)")
    train.add_argument("--trials", type=int, default=10, help="Optuna trials (module 04 uses 40)")
    train.add_argument("--if-missing", action="store_true", help="do nothing if a model already exists")
    sub.add_parser("serve", help="run the HTTP service")
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging("prediction", settings.log_level, settings.log_format)
    if args.command == "train":
        if args.if_missing and settings.model_path.exists() and settings.reference_path.exists():
            logger.info("model already at %s: nothing to do", settings.model_path)
            return 0
        from prediction_service.train import train

        train(settings, args.trials)
        return 0

    import uvicorn

    from prediction_service.app import create_app

    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, access_log=False, log_config=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
