"""The GenAI metrics, read through an in-memory OpenTelemetry reader (module 14)."""

import anthropic
import httpx
from fastapi.testclient import TestClient
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from llm_gateway.app import create_app
from llm_gateway.config import Settings

READER = InMemoryMetricReader()
metrics.set_meter_provider(MeterProvider(metric_readers=[READER]))  # the instruments exist already: they follow


class Failing:
    def create(self, body):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.example"))


def points():
    data = READER.get_metrics_data()
    found = {}
    for rm in data.resource_metrics if data else []:
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                found.setdefault(m.name, []).extend(m.data.data_points)
    return found


def test_tokens_duration_and_cost_per_model_and_client():
    ask = {"messages": [{"role": "user", "content": "Summarise the account, please."}]}
    with TestClient(create_app(Settings(_env_file=None, provider="fake"))) as c:
        reply = c.post("/v1/messages", json=ask, headers={"X-Client-ID": "telemetry-test"}).json()
    found = points()
    mine = [p for p in found["gen_ai.client.token.usage"] if p.attributes["client"] == "telemetry-test"]
    tokens = {p.attributes["gen_ai.token.type"]: p for p in mine}
    assert tokens["input"].sum >= reply["usage"]["input_tokens"]
    assert tokens["output"].attributes == {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "fake",
        "gen_ai.request.model": "fake-model",
        "client": "telemetry-test",
        "gen_ai.token.type": "output",
    }
    assert any(p.attributes["client"] == "telemetry-test" for p in found["gen_ai.client.operation.duration"])
    assert "llm_gateway.cost" in found
    # Never the content: no attribute anywhere holds the prompt.
    every = [str(v) for pts in found.values() for p in pts for v in p.attributes.values()]
    assert not any("Summarise" in v for v in every)


def test_errors_are_counted_with_their_type():
    with TestClient(create_app(Settings(_env_file=None, provider="fake"), Failing())) as c:
        ask = {"messages": [{"role": "user", "content": "hi"}]}
        assert c.post("/v1/messages", json=ask, headers={"X-Client-ID": "telemetry-errors"}).status_code == 502
    failed = [p for p in points()["gen_ai.client.operation.duration"] if p.attributes["client"] == "telemetry-errors"]
    assert [p.attributes["error.type"] for p in failed] == ["unreachable"]
