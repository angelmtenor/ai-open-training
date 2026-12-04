"""Settings, read from MCP_* environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[min(6, len(HERE.parents) - 1)]  # from the repo; an image sets MCP_COURSE_DIR


class Settings(BaseSettings):
    """Where the two MCP servers listen and which services they call (module 09: 20 s each)."""

    model_config = SettingsConfigDict(env_prefix="MCP_", extra="ignore")

    host: str = "127.0.0.1"  # 0.0.0.0 in a container, so other containers can reach it
    crm_port: int = 8001
    course_port: int = 8002
    crm_api_url: str = "http://127.0.0.1:8100"
    rag_url: str = "http://127.0.0.1:8102"
    timeout: float = 20.0
    # Module 15: crm-api wants a token. The MCP server gets its own (OAuth client credentials).
    # Empty token URL = no token (module 12).
    token_url: str = ""
    client_id: str = "crm-mcp"
    client_secret: str = ""
    course_dir: Path = REPO_ROOT  # where modules/*/README.md are, for read_module
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "json"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
