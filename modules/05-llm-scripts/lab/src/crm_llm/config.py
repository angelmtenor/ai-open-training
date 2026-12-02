"""Settings. Override with LLM_* environment variables or the .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = LAB_DIR.parents[2]
DEFAULT_MODELS = {"claude": "claude-opus-5-5", "ollama": "qwen3:4b"}


class Settings(BaseSettings):
    """Which LLM to use and where the CRM data is."""

    model_config = SettingsConfigDict(env_prefix="LLM_", env_file=".env", extra="ignore")

    provider: Literal["claude", "ollama"] = "claude"
    model: str = ""  # empty = the provider's default above
    ollama_url: str = "http://localhost:11434"
    max_tokens: int = 16000
    data_dir: Path = REPO_ROOT / "scenarios" / "acme_crm" / "data" / "raw"
    prompts_dir: Path = LAB_DIR / "prompts"

    @property
    def model_name(self) -> str:
        """The model actually used."""
        return self.model or DEFAULT_MODELS[self.provider]


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
