"""Settings. Override with AGENT_* environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Where the agent writes, and its limits."""

    model_config = SettingsConfigDict(env_prefix="AGENT_", env_file=".env", extra="ignore")

    output_dir: Path = LAB_DIR / "output"  # tasks, notes and the audit log; the CRM data itself is never modified
    max_steps: int = 8  # model calls per task, then the agent stops


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
