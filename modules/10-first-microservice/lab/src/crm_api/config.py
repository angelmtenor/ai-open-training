"""Settings, read from CRM_API_* environment variables or a .env file.

Configuration lives in the environment, never in the code: the same image runs on your laptop,
in Docker and in Kubernetes with different values (module 09, the runtime ladder).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = LAB_DIR.parents[2]


class Settings(BaseSettings):
    """Where the data is, where to listen and how to log."""

    model_config = SettingsConfigDict(env_prefix="CRM_API_", env_file=".env", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8100
    db_path: Path = LAB_DIR / "output" / "crm.db"
    db_url: str = ""  # postgresql://user:password@host/db — set it, and crm-api uses Postgres (module 12)
    scenario_dir: Path = REPO_ROOT / "scenarios" / "acme_crm"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "json"

    @property
    def db_target(self) -> Path | str:
        """Where crm-db is: the Postgres URL if one is set, else the SQLite file."""
        return self.db_url or self.db_path


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
