"""The scorer: a consumer that re-scores a customer when a `customer.updated` event arrives.

Only the customers that changed are scored again, minutes after their data landed, instead of
waiting for a nightly batch over all 789. Each score goes to the lake's serving area, one small
JSON document per customer, overwritten by the next score: scoring twice is harmless.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path

from servicekit import CallFailed, ServiceClient

from crm_platform.config import Settings
from crm_platform.lake import Lake
from crm_platform.pipeline import now

logger = logging.getLogger(__name__)

HEARTBEAT = Path("/tmp/heartbeat")  # noqa: S108 - the container's health check reads it


def beat() -> None:
    """Tell the health check this process is still looping."""
    HEARTBEAT.touch()


def score(event: dict, prediction: ServiceClient, lake: Lake) -> dict:
    """Ask the model service for one customer's risk and store it."""
    result = prediction.post("/predict", event["features"])
    record = {
        "customer_id": event["customer_id"],
        "as_of": event["as_of"],
        "run": event["run"],
        "churn_probability": result["churn_probability"],
        "level": result["level"],
        "model_version": result["model_version"],
        "scored": now(),
    }
    lake.put_json(f"serving/risk_scores/{event['customer_id']}.json", record)
    logger.info(
        "scored %s: %s (%.2f) from run %s",
        record["customer_id"],
        record["level"],
        record["churn_probability"],
        event["run"],
    )
    return record


def handler(lake: Lake, prediction: ServiceClient, wait: float = 5) -> Callable[[dict], None]:
    """`score`, retried until the model service answers: the events wait in the stream meanwhile."""

    def handle(event: dict) -> None:
        while True:
            beat()
            try:
                score(event, prediction, lake)
                return
            except CallFailed as exc:
                logger.warning("prediction unavailable (%s): retrying %s in %gs", exc, event["customer_id"], wait)
                time.sleep(wait)

    return handle


def client(settings: Settings) -> ServiceClient:
    """The HTTP client to the model service (module 11's, with timeout and retries)."""
    return ServiceClient("prediction", settings.prediction_url, timeout=5, retries=2, caller="scorer")
