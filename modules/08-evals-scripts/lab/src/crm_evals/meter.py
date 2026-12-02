"""Count tokens and cost across every model call of an eval run: quality per dollar is a metric too."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from crm_llm.llm import LLM, PRICES


@dataclass
class Meter:
    """Wraps an LLM's client and adds up the usage of every call."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    models: set[str] = field(default_factory=set)

    def attach(self, llm: LLM) -> LLM:
        """Make every call of this LLM go through the meter."""
        create, model = llm.client.messages.create, llm.settings.model_name
        meter = self

        class Messages:
            def create(self, **kwargs: Any) -> Any:  # noqa: ANN401
                reply = create(**kwargs)
                meter.calls += 1
                meter.input_tokens += reply.usage.input_tokens
                meter.output_tokens += reply.usage.output_tokens
                meter.models.add(model)
                return reply

        class Client:
            messages = Messages()

        llm.client = Client()
        return llm

    @property
    def cost(self) -> float:
        """Estimated US dollars (a mix of models is priced at the most expensive one)."""
        price_in, price_out = max((PRICES.get(m, (0.0, 0.0)) for m in self.models), default=(0.0, 0.0))
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000
