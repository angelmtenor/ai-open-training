"""The OpenAI-compatible door: translation both ways, streaming, and the shared budget."""

import json

from fastapi.testclient import TestClient

from llm_gateway.app import create_app
from llm_gateway.config import Settings
from llm_gateway.openai_compat import to_completion, to_messages, to_stream
from llm_gateway.providers import FakeProvider

CHAT = {"model": "default", "messages": [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}]}


class Recording(FakeProvider):
    def __init__(self, reply=None):
        self.calls, self.reply = [], reply

    def create(self, body):
        self.calls.append(body)
        return self.reply or super().create(body)


def gateway(provider, **kw):
    return TestClient(create_app(Settings(_env_file=None, provider="fake", **kw), provider))


def test_request_translation_with_tools():
    body = to_messages(
        {
            "model": "fast",
            "max_tokens": 300,
            "temperature": 0.1,
            "stop": "END",
            "messages": [
                {"role": "system", "content": "You are helpful."},
                {"role": "user", "content": [{"type": "text", "text": "Risk of C0754?"}, {"type": "image_url"}]},
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {"name": "get_account", "arguments": '{"id": "C0754"}'},
                        }
                    ],
                },
                {"role": "tool", "tool_call_id": "c1", "content": '{"risk": "high"}'},
            ],
            "tools": [{"type": "function", "function": {"name": "get_account", "parameters": {"type": "object"}}}],
            "tool_choice": "required",
        }
    )
    assert body["system"] == "You are helpful."
    assert body["max_tokens"] == 300
    assert body["stop_sequences"] == ["END"]
    assert body["temperature"] == 0.1
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "user"]
    assert body["messages"][0]["content"] == [{"type": "text", "text": "Risk of C0754?"}]
    assert body["messages"][1]["content"][0] == {
        "type": "tool_use",
        "id": "c1",
        "name": "get_account",
        "input": {"id": "C0754"},
    }
    assert body["messages"][2]["content"][0]["type"] == "tool_result"
    assert body["tools"][0]["input_schema"] == {"type": "object"}
    assert body["tool_choice"] == {"type": "any"}


def test_tool_choice_variants():
    tools = [{"type": "function", "function": {"name": "f"}}]
    base = {"messages": [{"role": "user", "content": "x"}], "tools": tools}
    assert to_messages({**base, "tool_choice": "auto"})["tool_choice"] == {"type": "auto"}
    named = {"type": "function", "function": {"name": "f"}}
    assert to_messages({**base, "tool_choice": named})["tool_choice"] == {"type": "tool", "name": "f"}
    assert "tools" not in to_messages({**base, "tool_choice": "none"})
    assert to_messages(base)["model"] == "default"


def test_reply_translation_with_tool_use():
    reply = {
        "id": "m1",
        "content": [
            {"type": "text", "text": "Let me check."},
            {"type": "tool_use", "id": "t1", "name": "f", "input": {"a": 1}},
        ],
        "stop_reason": "tool_use",
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }
    c = to_completion(reply, "default")
    msg = c["choices"][0]["message"]
    assert msg["content"] == "Let me check."
    assert msg["tool_calls"][0]["function"] == {"name": "f", "arguments": '{"a": 1}'}
    assert c["choices"][0]["finish_reason"] == "tool_calls"
    assert c["usage"] == {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    events = to_stream(c)
    assert events[-1] == "data: [DONE]\n\n"
    first = json.loads(events[0].removeprefix("data: "))
    assert first["object"] == "chat.completion.chunk"
    assert first["choices"][0]["delta"]["tool_calls"][0]["index"] == 0


def test_chat_completions_endpoint():
    provider = Recording()
    with gateway(provider) as c:
        r = c.post("/v1/chat/completions", json=CHAT, headers={"Authorization": "Bearer chat"})
        usage = c.get("/v1/usage").json()["used_today"]
        models = c.get("/v1/models").json()
    body = r.json()
    assert body["object"] == "chat.completion"
    assert body["model"] == "default"
    assert "[fake model]" in body["choices"][0]["message"]["content"]
    assert provider.calls[0]["system"] == "Be brief."
    assert provider.calls[0]["model"] == "fake-model"
    assert "chat" in usage  # the bearer value names the client
    assert [m["id"] for m in models["data"]] == ["default", "fast"]


def test_chat_completions_streaming():
    with gateway(Recording()) as c:
        r = c.post("/v1/chat/completions", json={**CHAT, "stream": True})
    assert r.headers["content-type"].startswith("text/event-stream")
    events = [line for line in r.text.split("\n\n") if line]
    assert events[-1] == "data: [DONE]"
    assert json.loads(events[1].removeprefix("data: "))["choices"][0]["finish_reason"] == "stop"


def test_chat_completions_errors():
    with gateway(Recording(), daily_token_budget=1) as c:
        assert c.post("/v1/chat/completions", json={"messages": []}).status_code == 422
        assert c.post("/v1/chat/completions", json={**CHAT, "model": "gpt-9"}).status_code == 400
        assert c.post("/v1/chat/completions", json=CHAT).status_code == 200
        assert c.post("/v1/chat/completions", json=CHAT).status_code == 429  # same budget as /v1/messages
