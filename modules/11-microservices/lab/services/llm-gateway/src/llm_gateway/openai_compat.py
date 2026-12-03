"""Translate OpenAI's Chat Completions format to the Messages API and back.

Many chat apps (Open WebUI, LibreChat…) speak OpenAI's format. The gateway accepts it at
`POST /v1/chat/completions`, converts it, and runs it through the same path as `/v1/messages`:
same routing, budget and logs. Text and tool calls are translated; images are not.

Streaming: when a client asks for `stream`, the gateway still calls the provider once and sends
the whole answer as one chunk, in the streaming format. Simple, and every client understands it.
"""

from __future__ import annotations

import json
import time
from typing import Any

STOP_REASONS = {"end_turn": "stop", "stop_sequence": "stop", "max_tokens": "length", "tool_use": "tool_calls"}


def _text(content: Any) -> str:  # noqa: ANN401 - str or a list of parts
    """OpenAI content is a string or a list of parts; keep the text parts."""
    if isinstance(content, str):
        return content
    return "".join(p.get("text", "") for p in content or [] if isinstance(p, dict) and p.get("type") == "text")


def _append(messages: list[dict[str, Any]], role: str, blocks: list[dict[str, Any]]) -> None:
    """The Messages API wants user and assistant turns to alternate: merge consecutive ones."""
    if messages and messages[-1]["role"] == role:
        messages[-1]["content"] += blocks
    else:
        messages.append({"role": role, "content": blocks})


def _tool_choice(choice: Any) -> dict[str, Any] | None:  # noqa: ANN401 - str or dict
    """OpenAI's tool_choice -> the Messages API's."""
    if choice == "required":
        return {"type": "any"}
    if isinstance(choice, dict) and choice.get("type") == "function":
        return {"type": "tool", "name": choice["function"]["name"]}
    return {"type": "auto"} if choice == "auto" else None


def to_messages(body: dict[str, Any]) -> dict[str, Any]:
    """An OpenAI chat request -> a Messages API request."""
    system: list[str] = []
    messages: list[dict[str, Any]] = []
    for m in body.get("messages", []):
        role = m.get("role")
        if role in {"system", "developer"}:
            system.append(_text(m.get("content")))
        elif role == "user":
            _append(messages, "user", [{"type": "text", "text": _text(m.get("content"))}])
        elif role == "assistant":
            blocks: list[dict[str, Any]] = []
            if text := _text(m.get("content")):
                blocks.append({"type": "text", "text": text})
            for call in m.get("tool_calls") or []:
                args = call["function"].get("arguments") or "{}"
                blocks.append(
                    {"type": "tool_use", "id": call["id"], "name": call["function"]["name"], "input": json.loads(args)}
                )
            _append(messages, "assistant", blocks)
        elif role == "tool":
            result = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": _text(m.get("content"))}
            _append(messages, "user", [result])
    out: dict[str, Any] = {
        "model": body.get("model") or "default",
        "max_tokens": body.get("max_completion_tokens") or body.get("max_tokens") or 1024,
        "messages": messages,
    }
    if system:
        out["system"] = "\n\n".join(system)
    if "temperature" in body:
        out["temperature"] = body["temperature"]
    if body.get("stop"):
        out["stop_sequences"] = [body["stop"]] if isinstance(body["stop"], str) else body["stop"]
    if body.get("tools") and body.get("tool_choice") != "none":
        out["tools"] = [
            {
                "name": t["function"]["name"],
                "description": t["function"].get("description", ""),
                "input_schema": t["function"].get("parameters") or {"type": "object", "properties": {}},
            }
            for t in body["tools"]
            if t.get("type") == "function"
        ]
        if choice := _tool_choice(body.get("tool_choice")):
            out["tool_choice"] = choice
    return out


def to_completion(reply: dict[str, Any], model_alias: str) -> dict[str, Any]:
    """A Messages API reply -> an OpenAI chat completion. The client sees the alias it asked for."""
    text = "".join(b["text"] for b in reply["content"] if b["type"] == "text")
    calls = [
        {"id": b["id"], "type": "function", "function": {"name": b["name"], "arguments": json.dumps(b["input"])}}
        for b in reply["content"]
        if b["type"] == "tool_use"
    ]
    message: dict[str, Any] = {"role": "assistant", "content": text or None}
    if calls:
        message["tool_calls"] = calls
    usage = reply["usage"]
    return {
        "id": f"chatcmpl-{reply['id']}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model_alias,
        "choices": [{"index": 0, "message": message, "finish_reason": STOP_REASONS.get(reply["stop_reason"], "stop")}],
        "usage": {
            "prompt_tokens": usage["input_tokens"],
            "completion_tokens": usage["output_tokens"],
            "total_tokens": usage["input_tokens"] + usage["output_tokens"],
        },
    }


def to_stream(completion: dict[str, Any]) -> list[str]:
    """One completion as server-sent events: one content chunk, one final chunk, [DONE]."""
    choice = completion["choices"][0]
    delta = {k: v for k, v in choice["message"].items() if v is not None}
    if "tool_calls" in delta:
        delta["tool_calls"] = [{"index": i, **c} for i, c in enumerate(delta["tool_calls"])]
    base = {k: completion[k] for k in ("id", "created", "model")} | {"object": "chat.completion.chunk"}
    chunks = [
        {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
        {
            **base,
            "choices": [{"index": 0, "delta": {}, "finish_reason": choice["finish_reason"]}],
            "usage": completion["usage"],
        },
    ]
    return [f"data: {json.dumps(c)}\n\n" for c in chunks] + ["data: [DONE]\n\n"]
