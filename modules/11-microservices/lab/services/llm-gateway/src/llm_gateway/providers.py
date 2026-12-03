"""The providers behind the gateway. Each turns a Messages API request into a Messages API reply.

Claude and Ollama (0.14+) both speak the Messages API, so one SDK covers both, as in module 05.
The fake provider needs nothing: it lets you run the whole system without a key or a GPU.
"""

from __future__ import annotations

from typing import Any, Protocol

import anthropic

from llm_gateway.config import Settings


class Provider(Protocol):
    """Anything that can answer a Messages API request."""

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        """Send the request, return the reply as JSON-ready data."""
        ...


class AnthropicProvider:
    """Claude, or Ollama through its Anthropic-compatible endpoint."""

    def __init__(self, client: anthropic.Anthropic) -> None:
        """Wrap a configured SDK client."""
        self.client = client

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        """One Messages API call."""
        return self.client.messages.create(**body).model_dump(mode="json")


class FakeProvider:
    """A canned answer, sized like a real one. Not a model: it only proves the wiring works."""

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        """Answer with a note and the start of the last user message."""
        last = body["messages"][-1]["content"]
        text = last if isinstance(last, str) else " ".join(b.get("text", "") for b in last if isinstance(b, dict))
        reply = (
            "[fake model] This answer is a placeholder: set LLM_GATEWAY_PROVIDER to claude or ollama "
            f"for a real one. The prompt began: {' '.join(text.split())[:160]}…"
        )
        if tools := [t["name"] for t in body.get("tools", [])]:
            reply += f" Tools offered: {', '.join(tools)}."
        prompt_chars = sum(len(str(m["content"])) for m in body["messages"]) + len(str(body.get("system", "")))
        return {
            "id": "msg_fake",
            "type": "message",
            "role": "assistant",
            "model": body["model"],
            "content": [{"type": "text", "text": reply}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": prompt_chars // 4, "output_tokens": len(reply) // 4},
        }


def make_provider(settings: Settings) -> Provider:
    """The provider the settings ask for. The SDK's own retries are off: one place retries, the caller."""
    if settings.provider == "fake":
        return FakeProvider()
    if settings.provider == "ollama":
        client = anthropic.Anthropic(
            base_url=settings.ollama_url, api_key="ollama", timeout=settings.provider_timeout, max_retries=0
        )
        return AnthropicProvider(client)
    key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
    return AnthropicProvider(anthropic.Anthropic(api_key=key, timeout=settings.provider_timeout, max_retries=0))
