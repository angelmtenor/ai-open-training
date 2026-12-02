"""One small wrapper around the Anthropic SDK, used for Claude AND for local models.

Ollama (0.14+) speaks the same Messages API, so switching provider only changes the base URL and
the model name. Your code never depends on a provider: change one line in .env.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from string import Template
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from crm_llm.config import Settings

# US dollars per million tokens (input, output). Local models cost nothing per token.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class Answer:
    """The text plus what it cost: always look at both."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    seconds: float

    @property
    def cost(self) -> float:
        """Estimated cost in US dollars."""
        price_in, price_out = PRICES.get(self.model, (0.0, 0.0))
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000

    def stats(self) -> str:
        """One line for the terminal."""
        return (
            f"{self.model} · {self.input_tokens} in / {self.output_tokens} out tokens"
            f" · {self.seconds:.1f} s · ${self.cost:.4f}"
        )


def make_client(settings: Settings) -> anthropic.Anthropic:
    """Claude reads ANTHROPIC_API_KEY from the environment; Ollama needs a dummy key."""
    if settings.provider == "ollama":
        return anthropic.Anthropic(base_url=settings.ollama_url, api_key="ollama")
    return anthropic.Anthropic()


def text_of(message: Any) -> str:  # noqa: ANN401 - an SDK Message
    """Join the text blocks of a reply (it can also contain thinking or tool_use blocks)."""
    return "".join(block.text for block in message.content if block.type == "text").strip()


class LLM:
    """`ask` for text, `ask_json` for validated data, `create` for full control (tools)."""

    def __init__(self, settings: Settings, client: Any = None) -> None:  # noqa: ANN401
        """Use the given client (tests pass a fake one) or build the real one."""
        self.settings = settings
        self.client: Any = client or make_client(settings)  # Any: tests swap in a fake client

    def prompt(self, name: str, **values: str) -> str:
        """Load prompts/<name>.md and fill its $placeholders. Prompts are files, under version control."""
        template = (self.settings.prompts_dir / f"{name}.md").read_text(encoding="utf-8")
        return Template(template).substitute(values)

    def create(self, messages: list[dict], system: str = "", tools: list[dict] | None = None) -> Any:  # noqa: ANN401
        """One raw Messages API call."""
        extra: dict[str, Any] = {"tools": tools} if tools else {}
        return self.client.messages.create(
            model=self.settings.model_name,
            max_tokens=self.settings.max_tokens,
            system=system,
            messages=messages,
            **extra,
        )

    def ask(self, prompt: str, system: str = "", history: list[dict] | None = None) -> Answer:
        """Send one user message (after an optional history) and return the text with its stats."""
        start = time.perf_counter()
        reply = self.create([*(history or []), {"role": "user", "content": prompt}], system)
        return Answer(
            text=text_of(reply),
            model=self.settings.model_name,
            input_tokens=reply.usage.input_tokens,
            output_tokens=reply.usage.output_tokens,
            seconds=time.perf_counter() - start,
        )

    def ask_json[T: BaseModel](
        self, prompt: str, schema: type[T], system: str = "", retries: int = 1
    ) -> tuple[T, Answer]:
        """Ask for JSON matching a Pydantic model; validate it; on failure, show the model its error and retry.

        This works with any provider. Claude can also guarantee the format itself
        (`client.messages.parse(..., output_format=Model)`), but never skip the validation.
        """
        schema_text = schema.model_json_schema()
        system = f"{system}\n\nReply with ONLY a JSON object that matches this JSON schema:\n{schema_text}"
        history: list[dict] = []
        for _ in range(retries + 1):
            answer = self.ask(prompt, system, history)
            try:
                return schema.model_validate_json(_strip_fences(answer.text)), answer
            except ValidationError as err:
                history += [{"role": "user", "content": prompt}, {"role": "assistant", "content": answer.text}]
                prompt = f"That JSON is not valid:\n{err}\nReply again with corrected JSON only."
        raise ValueError(f"no valid {schema.__name__} after {retries + 1} attempts")


def _strip_fences(text: str) -> str:
    """Models sometimes wrap JSON in ```json fences or add a sentence: keep the outermost {...}."""
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text
