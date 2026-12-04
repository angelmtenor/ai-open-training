"""Module 10's settings (CRM_API_*), plus where the two dependencies are and how long to wait for them."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from crm_api.config import Settings as BaseSettings
from pydantic_settings import SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]
LAB_DIR = SERVICE_DIR.parents[1]


class Settings(BaseSettings):
    """The timeouts come from module 09's architecture.yaml, call by call."""

    model_config = SettingsConfigDict(env_prefix="CRM_API_", extra="ignore")  # no .env: nothing secret here

    db_path: Path = LAB_DIR / "output" / "crm.db"
    prompts_dir: Path = SERVICE_DIR / "prompts"
    # crm-api -> prediction: 2 s, then the rule-based health score.
    prediction_url: str = "http://127.0.0.1:8101"
    prediction_timeout: float = 2.0
    prediction_retries: int = 1
    # crm-api -> llm-gateway: 90 s, then the risk and reasons without a written summary.
    gateway_url: str = "http://127.0.0.1:8103"
    gateway_timeout: float = 90.0
    llm_model: str = "default"
    # Circuit breaker, per dependency: open after this many failures in a row, for this many seconds.
    breaker_threshold: int = 3
    breaker_cooldown: float = 15.0
    # Module 15: bearer tokens. Empty issuer = no check (modules 10 to 14).
    auth_issuer: str = ""
    auth_jwks_url: str = ""
    auth_audience: str = "crm-api"
    auth_role: str = "crm-reader"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
