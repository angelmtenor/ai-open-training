import json

import httpx
import pytest
from servicekit import CallFailed, ServiceClient

from crm_platform import events, scorer

EVENT = {
    "type": "customer.updated",
    "customer_id": "C0754",
    "as_of": "2026-06-30",
    "run": "2026-07-02",
    "features": {"customer_id": "C0754", "plan": "business", "active_ratio_3m": 0.2},
}
PREDICTION = {"customer_id": "C0754", "churn_probability": 0.83, "level": "high", "model_version": "abc123"}


def prediction(status=200, calls=None):
    def answer(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(json.loads(request.content))
        return httpx.Response(status, json=PREDICTION if status == 200 else {"detail": "down"})

    return ServiceClient("prediction", "http://prediction", timeout=1, retries=0, transport=httpx.MockTransport(answer))


def test_score_writes_the_latest_score_to_the_lake(lake, tmp_path, monkeypatch):
    monkeypatch.setattr(scorer, "HEARTBEAT", tmp_path / "beat")
    calls = []
    record = scorer.score(EVENT, prediction(calls=calls), lake)
    assert calls == [EVENT["features"]]  # the event carries everything the model needs
    stored = lake.get_json("serving/risk_scores/C0754.json")
    assert stored == record
    assert stored["level"] == "high"
    assert stored["run"] == "2026-07-02"


def test_handler_waits_for_the_model_service(lake, tmp_path, monkeypatch):
    monkeypatch.setattr(scorer, "HEARTBEAT", tmp_path / "beat")
    answers = iter([503, 200])

    def flaky(request):
        code = next(answers)
        return httpx.Response(code, json=PREDICTION if code == 200 else {})

    client = ServiceClient("prediction", "http://p", timeout=1, retries=0, transport=httpx.MockTransport(flaky))
    waits = []
    monkeypatch.setattr(scorer.time, "sleep", waits.append)
    scorer.handler(lake, client, wait=3)(EVENT)
    assert waits == [3]
    assert lake.get_json("serving/risk_scores/C0754.json")["churn_probability"] == 0.83
    assert (tmp_path / "beat").exists()


def test_score_fails_loudly_when_prediction_is_down(lake):
    with pytest.raises(CallFailed):
        scorer.score(EVENT, prediction(status=503), lake)
    assert lake.get_json("serving/risk_scores/C0754.json") is None


class FakeProducer:
    def __init__(self, config, fail=False):
        self.config, self.sent, self.fail = config, [], fail

    def produce(self, topic, key, value, on_delivery):
        self.sent.append((topic, key, json.loads(value)))
        on_delivery("broker said no" if self.fail else None, type("Msg", (), {"key": lambda _: key.encode()})())

    def poll(self, timeout):
        return 0

    def flush(self, timeout):
        return 0


def test_kafka_bus(settings, monkeypatch):
    monkeypatch.setattr(events, "Producer", FakeProducer)
    bus = events.KafkaBus(settings)
    assert bus.producer.config["enable.idempotence"] is True
    bus.publish("C0754", EVENT)
    bus.flush()
    assert bus.producer.sent == [("crm.customer.updated", "C0754", EVENT)]

    monkeypatch.setattr(events, "Producer", lambda config: FakeProducer(config, fail=True))
    bad = events.KafkaBus(settings)
    bad.publish("C0754", EVENT)
    with pytest.raises(RuntimeError, match="broker said no"):
        bad.flush()


class FakeMessage:
    def __init__(self, value, error=None):
        self._value, self._error = value, error

    def value(self):
        return self._value

    def error(self):
        return self._error


class FakeConsumer:
    def __init__(self, config):
        self.config = config
        self.queue = [None, FakeMessage(b"", error="partition EOF"), FakeMessage(json.dumps(EVENT).encode())]
        self.committed, self.closed = [], False

    def subscribe(self, topics):
        self.topics = topics

    def poll(self, timeout):
        return self.queue.pop(0) if self.queue else None

    def commit(self, message, asynchronous):
        self.committed.append(message)

    def close(self):
        self.closed = True


def test_consume_commits_after_handling(settings, monkeypatch):
    made = []
    monkeypatch.setattr(events, "Consumer", lambda config: made.append(FakeConsumer(config)) or made[-1])
    seen = []
    polls = iter(range(4))
    events.consume(settings, "scorer", seen.append, lambda: next(polls, None) is not None)
    consumer = made[0]
    assert consumer.config["enable.auto.commit"] is False
    assert consumer.topics == ["crm.customer.updated"]
    assert seen == [EVENT]
    assert len(consumer.committed) == 1
    assert consumer.closed
