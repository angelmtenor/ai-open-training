"""The event stream: `customer.updated` events on a Kafka topic (Redpanda in the stack).

The key is the customer id, so all events of one customer go to the same partition and are read
in order. The value is JSON. Delivery is at least once: consumers must cope with a repeat.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

from confluent_kafka import Consumer, KafkaError, Message, Producer

from crm_platform.config import Settings

logger = logging.getLogger(__name__)


class KafkaBus:
    """Publish events to the topic. `flush` raises if the broker did not store all of them."""

    def __init__(self, settings: Settings) -> None:
        """One idempotent producer: a retried send is not stored twice."""
        self.topic = settings.topic
        self.producer = Producer({"bootstrap.servers": settings.kafka, "enable.idempotence": True})
        self.errors: list[str] = []

    def _delivered(self, err: KafkaError | None, msg: Message) -> None:
        if err is not None:
            self.errors.append(f"{msg.key()!r}: {err}")

    def publish(self, key: str, event: dict) -> None:
        """Queue one event."""
        self.producer.produce(self.topic, key=key, value=json.dumps(event, default=str), on_delivery=self._delivered)
        self.producer.poll(0)

    def flush(self, timeout: float = 30) -> None:
        """Wait until every queued event is acknowledged."""
        left = self.producer.flush(timeout)
        if left or self.errors:
            errors, self.errors = self.errors, []
            raise RuntimeError(f"{left} event(s) not delivered; errors: {errors[:3]}")


def consume(settings: Settings, group: str, handle: Callable[[dict], None], running: Callable[[], bool]) -> None:
    """Read events as a consumer group and call `handle` on each one.

    The offset is committed only after `handle` succeeded: if the process dies in between, the
    event is read again (at least once). `handle` raising stops the loop; the caller restarts.
    """
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka,
            "group.id": group,
            "auto.offset.reset": "earliest",  # a new group starts from the first event
            "enable.auto.commit": False,
        }
    )
    consumer.subscribe([settings.topic])
    try:
        while running():
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                logger.warning("stream: %s", msg.error())
                continue
            handle(json.loads(msg.value() or b"{}"))
            consumer.commit(message=msg, asynchronous=False)
    finally:
        consumer.close()
