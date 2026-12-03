"""LLM metrics, in OpenTelemetry's GenAI semantic conventions (module 14).

The same numbers as the gateway's log line, as metrics a dashboard can sum and alert on: tokens,
duration and cost per model, provider and client. Names and attributes follow the conventions
(`gen_ai.client.token.usage`, `gen_ai.request.model`…), so any OpenTelemetry backend understands
them. Never the prompt or the answer.

Without an OpenTelemetry SDK (module 11, the tests) these calls do nothing.
"""

from __future__ import annotations

from opentelemetry import metrics, trace

meter = metrics.get_meter("llm_gateway")
# Bucket boundaries from the conventions: tokens grow by powers of 4, seconds by powers of 2.
TOKENS = meter.create_histogram(
    "gen_ai.client.token.usage",
    unit="{token}",
    description="Tokens per call, by type (input or output)",
    explicit_bucket_boundaries_advisory=[1, 4, 16, 64, 256, 1024, 4096, 16384, 65536, 262144],
)
DURATION = meter.create_histogram(
    "gen_ai.client.operation.duration",
    unit="s",
    description="Time of one provider call",
    explicit_bucket_boundaries_advisory=[
        0.01,
        0.02,
        0.04,
        0.08,
        0.16,
        0.32,
        0.64,
        1.28,
        2.56,
        5.12,
        10.24,
        20.48,
        40.96,
    ],
)
COST = meter.create_counter("llm_gateway.cost", unit="USD", description="Estimated spend (module 05's price list)")


def attributes(provider: str, model: str, client: str) -> dict[str, str]:
    """Who called which model where. Few distinct values: safe as metric labels."""
    return {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": provider,
        "gen_ai.request.model": model,
        "client": client,
    }


def record_call(attrs: dict[str, str], tokens_in: int, tokens_out: int, seconds: float, cost: float) -> None:
    """A successful call: tokens, duration, cost, and the same facts on the request's trace span."""
    TOKENS.record(tokens_in, {**attrs, "gen_ai.token.type": "input"})
    TOKENS.record(tokens_out, {**attrs, "gen_ai.token.type": "output"})
    DURATION.record(seconds, attrs)
    COST.add(cost, attrs)
    trace.get_current_span().set_attributes(
        {**attrs, "gen_ai.usage.input_tokens": tokens_in, "gen_ai.usage.output_tokens": tokens_out}
    )


def record_error(attrs: dict[str, str], seconds: float, error_type: str) -> None:
    """A failed call: its duration, with `error.type`, so errors per model can be counted."""
    DURATION.record(seconds, {**attrs, "error.type": error_type})
    trace.get_current_span().set_attributes({**attrs, "error.type": error_type})
