"""Settings, read from LLM_GATEWAY_* environment variables or services/llm-gateway/.env.

This is the ONLY service with an LLM API key. The key lives in this service's own .env file, which
no other service reads.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]
# Per provider: (the "default" model, the "fast" model). Clients ask for an alias, not a model.
MODELS = {
    "claude": ("claude-opus-5-5", "claude-haiku-5-5"),
    "ollama": ("qwen3:4b", "qwen3:4b"),
    "fake": ("fake-model", "fake-model"),
}


class Settings(BaseSettings):
    """Which provider, which models, how much each client may spend."""

    model_config = SettingsConfigDict(env_prefix="LLM_GATEWAY_", env_file=SERVICE_DIR / ".env", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8103
    # fake: no key, no model; a canned answer that shows the plumbing works. Switch to claude or ollama.
    provider: Literal["claude", "ollama", "fake"] = "fake"
    anthropic_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("LLM_GATEWAY_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY")
    )
    ollama_url: str = "http://localhost:11434"
    model_default: str = ""  # empty = the provider's default in MODELS
    model_fast: str = ""
    provider_timeout: float = 45.0  # module 09: llm-gateway -> llm-provider, 45 s
    daily_token_budget: int = Field(default=200_000, description="Input + output tokens per client per day")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "json"

    @property
    def aliases(self) -> dict[str, str]:
        """Model routing: the alias a client asks for -> the model actually called."""
        default, fast = MODELS[self.provider]
        return {"default": self.model_default or default, "fast": self.model_fast or fast}


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
