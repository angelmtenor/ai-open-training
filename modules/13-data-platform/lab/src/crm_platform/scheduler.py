"""The scheduler: every few seconds, run the pipeline for each landed date that has no run yet.

A cron job runs at fixed times whether or not data came. This one is a *sensor*: it reacts to data
landing, which is what most pipelines really want. Either way the same three rules apply:

- **Idempotent**: a date with a run record is done; running the loop twice changes nothing.
- **Retried**: a technical failure (the lake or the stream down) is retried with back-off.
  A blocked gate is not retried: the data is wrong, and only a new export can fix it.
- **Observable**: every run logs its outcome, and a failure logs an ALERT line.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date

from crm_platform.config import Settings
from crm_platform.lake import Lake
from crm_platform.pipeline import Bus, run
from crm_platform.scorer import beat

logger = logging.getLogger(__name__)


def pending(lake: Lake) -> list[str]:
    """Landed dates without a run record, oldest first."""
    done = {d for d in lake.folders("runs/") if lake.get_json(f"runs/{d}/_run.json")}
    return [d for d in lake.folders("landing/") if d not in done]


def run_with_retries(settings: Settings, lake: Lake, day: str, bus: Bus, sleep: Callable = time.sleep) -> dict | None:
    """Run one date; retry technical failures; return the run record, or None if every attempt failed."""
    for attempt in range(1, settings.retries + 2):
        try:
            return run(settings, lake, date.fromisoformat(day), bus)
        except Exception as exc:  # any failure: the lake, the stream, a bug
            logger.warning("run %s attempt %d failed: %s", day, attempt, exc)
            if attempt <= settings.retries:
                sleep(2**attempt)
    logger.error("ALERT run %s failed %d times; will try again on the next tick", day, settings.retries + 1)
    return None


def tick(settings: Settings, lake: Lake, bus: Bus) -> list[dict | None]:
    """One look at the landing zone."""
    return [run_with_retries(settings, lake, day, bus) for day in pending(lake)]


def loop(settings: Settings, lake: Lake, bus: Bus, running: Callable[[], bool]) -> None:
    """Tick, wait, repeat, until asked to stop."""
    logger.info("scheduler: looking at landing/ every %ds", settings.every)
    while running():
        beat()
        tick(settings, lake, bus)
        for _ in range(settings.every):
            if not running():
                break
            beat()
            time.sleep(1)
