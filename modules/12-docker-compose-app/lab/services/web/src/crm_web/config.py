"""Settings, read from WEB_* environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Where crm-api and rag are, and how long to wait (module 09's architecture.yaml)."""

    model_config = SettingsConfigDict(env_prefix="WEB_", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8104
    crm_api_url: str = "http://127.0.0.1:8100"
    crm_api_timeout: float = 120.0  # web -> crm-api: 120 s (the insight may wait for the LLM)
    rag_url: str = "http://127.0.0.1:8102"
    rag_timeout: float = 60.0  # web -> rag: 60 s, then hide the knowledge-base box
    # Module 15: oauth2-proxy signs the user in and passes their token; web checks it and sends it on
    # to crm-api. Empty issuer = no sign-in (module 12).
    auth_issuer: str = ""
    auth_jwks_url: str = ""
    auth_audience: str = "crm-api"  # the token is for crm-api: web only checks it and passes it on
    sign_out_url: str = ""
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "json"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
