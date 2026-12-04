"""Routing, budgets, error mapping and the fake provider."""

from datetime import date

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

from llm_gateway import cli
from llm_gateway.app import cost_usd, create_app
from llm_gateway.budget import TokenBudget
from llm_gateway.config import Settings
from llm_gateway.providers import AnthropicProvider, FakeProvider, make_provider

ASK = {"messages": [{"role": "user", "content": "Hello there"}]}


def settings(**kw) -> Settings:
    return Settings(_env_file=None, **{"provider": "fake", **kw})


def gateway(impl=None, **kw) -> TestClient:
    return TestClient(create_app(settings(**kw), impl))


class Raising:
    def __init__(self, err):
        self.err = err

    def create(self, body):
        raise self.err


REQ = httpx.Request("POST", "https://api.example/v1/messages")


def test_fake_answer_in_messages_format():
    with gateway() as c:
        r = c.post("/v1/messages", json=ASK, headers={"X-Client-ID": "crm-api"})
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "message"
    assert body["model"] == "fake-model"
    assert "Hello there" in body["content"][0]["text"]
    assert body["usage"]["output_tokens"] > 0


def test_fake_names_the_tools_it_was_offered():
    # How you check, without a key, that a chat app passes its tools on to the model.
    tool = {"name": "get_account", "input_schema": {"type": "object"}}
    reply = FakeProvider().create({**ASK, "model": "m", "tools": [tool]})
    assert reply["content"][0]["text"].endswith("Tools offered: get_account.")


def test_routing_and_allowlist():
    calls = []

    class Recording(FakeProvider):
        def create(self, body):
            calls.append(body)
            return super().create(body)

    with gateway(Recording(), model_default="big", model_fast="small") as c:
        assert c.post("/v1/messages", json={**ASK, "model": "fast"}).status_code == 200
        assert c.post("/v1/messages", json={**ASK, "model": "big", "temperature": 0.2}).status_code == 200
        r = c.post("/v1/messages", json={**ASK, "model": "gpt-9"})
    assert [b["model"] for b in calls] == ["small", "big"]
    assert calls[1]["temperature"] == 0.2  # unknown fields pass through
    assert r.status_code == 400
    assert r.json()["error"]["type"] == "invalid_request_error"


def test_budget_per_client():
    with gateway(daily_token_budget=10) as c:
        assert c.post("/v1/messages", json=ASK, headers={"X-Client-ID": "rag"}).status_code == 200
        r = c.post("/v1/messages", json=ASK, headers={"X-Client-ID": "rag"})
        assert r.status_code == 429
        assert r.json()["error"]["type"] == "rate_limit_error"
        assert c.post("/v1/messages", json=ASK, headers={"X-Client-ID": "crm-api"}).status_code == 200
        usage = c.get("/v1/usage").json()
    assert usage["daily_budget"] == 10
    assert set(usage["used_today"]) == {"rag", "crm-api"}


def test_budget_resets_each_day():
    day = [date(2026, 7, 1)]
    b = TokenBudget(100, today=lambda: day[0])
    b.add("rag", 150)
    assert b.remaining("rag") == 0
    day[0] = date(2026, 7, 2)
    assert b.remaining("rag") == 100
    assert b.report() == {}


@pytest.mark.parametrize(
    ("err", "status"),
    [
        (anthropic.APITimeoutError(REQ), 504),
        (anthropic.APIConnectionError(request=REQ), 502),
        (anthropic.InternalServerError("boom", response=httpx.Response(500, request=REQ), body=None), 502),
        (anthropic.BadRequestError("bad", response=httpx.Response(400, request=REQ), body=None), 400),
    ],
)
def test_provider_errors(err, status):
    with gateway(Raising(err)) as c:
        r = c.post("/v1/messages", json=ASK)
    assert r.status_code == status
    assert r.json()["type"] == "error"


def test_invalid_request_is_422():
    with gateway() as c:
        assert c.post("/v1/messages", json={"messages": []}).status_code == 422
        assert c.post("/v1/messages", json={**ASK, "max_tokens": 0}).status_code == 422


def test_readiness():
    with gateway() as c:
        assert c.get("/healthz").json() == {"status": "ok"}
        assert c.get("/readyz").json()["provider"] == "fake"
    with gateway(FakeProvider(), provider="claude", anthropic_api_key=None) as c:
        r = c.get("/readyz")
    assert r.status_code == 503
    assert "API key" in r.json()["reason"]


def test_make_provider():
    assert isinstance(make_provider(settings()), FakeProvider)
    assert isinstance(make_provider(settings(provider="ollama")), AnthropicProvider)
    claude = make_provider(settings(provider="claude", anthropic_api_key="sk-test"))
    assert isinstance(claude, AnthropicProvider)
    assert claude.client.max_retries == 0


def test_anthropic_provider_passes_through():
    class FakeSDK:
        class messages:
            @staticmethod
            def create(**body):
                return anthropic.types.Message(
                    id="m",
                    type="message",
                    role="assistant",
                    model=body["model"],
                    content=[{"type": "text", "text": "hi"}],
                    stop_reason="end_turn",
                    usage={"input_tokens": 3, "output_tokens": 1},
                )

    reply = AnthropicProvider(FakeSDK()).create({"model": "x", "max_tokens": 5, "messages": []})
    assert reply["content"][0]["text"] == "hi"


def test_cost():
    assert cost_usd("claude-haiku-5-5", 1_000_000, 0) == pytest.approx(0.10)
    assert cost_usd("qwen3:4b", 5000, 5000) == 0


def test_key_is_secret():
    s = settings(provider="claude", anthropic_api_key="sk-secret")
    assert "sk-secret" not in repr(s)


def test_cli_serve(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.append(kw))
    assert cli.main(["serve"]) == 0
    assert calls[0]["port"] == 8103


def test_the_key_can_come_from_a_secret_file(tmp_path, monkeypatch):
    # Module 15: Docker mounts the key as /run/secrets/anthropic_api_key, not as an environment variable.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("LLM_GATEWAY_ANTHROPIC_API_KEY", raising=False)
    (tmp_path / "anthropic_api_key").write_text("sk-test-from-file\n")
    s = Settings(_env_file=None, _secrets_dir=tmp_path)
    assert s.anthropic_api_key is not None
    assert s.anthropic_api_key.get_secret_value() == "sk-test-from-file"


def test_an_empty_key_is_no_key(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("LLM_GATEWAY_ANTHROPIC_API_KEY", raising=False)
    (tmp_path / "anthropic_api_key").write_text("")
    assert Settings(_env_file=None, _secrets_dir=tmp_path).anthropic_api_key is None
