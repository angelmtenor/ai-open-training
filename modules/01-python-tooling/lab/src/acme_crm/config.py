"""Typed settings, read from the environment and an optional .env file.

One place for configuration means no `os.getenv` scattered through the code, validation at
startup instead of a crash halfway through a run, and the same code in dev, CI and production.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings. Each field maps to an `ACME_*` environment variable."""

    model_config = SettingsConfigDict(env_prefix="ACME_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "text"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
