"""Settings: where the scenario lives and where outputs go. Override with CRM_* environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = LAB_DIR.parents[2]


class Settings(BaseSettings):
    """Pipeline settings."""

    model_config = SettingsConfigDict(env_prefix="CRM_", env_file=".env", extra="ignore")

    scenario_dir: Path = REPO_ROOT / "scenarios" / "acme_crm"
    output_dir: Path = LAB_DIR / "output"
    inbox_dir: Path = LAB_DIR / "inbox"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
