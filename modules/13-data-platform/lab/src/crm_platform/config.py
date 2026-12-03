"""Settings. Override with PLATFORM_* environment variables (compose.yaml sets them in the stack)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

HERE = Path(__file__).resolve()
LAB_DIR = HERE.parents[min(2, len(HERE.parents) - 1)]  # installed in a container: there is no lab
REPO_ROOT = LAB_DIR.parents[min(2, len(LAB_DIR.parents) - 1)]


class Settings(BaseSettings):
    """Where the lake, the stream, the registry and the model service are, and the gate's limits."""

    model_config = SettingsConfigDict(env_prefix="PLATFORM_", env_file=".env", extra="ignore")

    # Object storage (S3 API)
    s3_url: str = "http://127.0.0.1:8333"
    s3_access_key: str = "lake"
    s3_secret_key: SecretStr = SecretStr("")
    bucket: str = "lake"
    # Event stream (Kafka API)
    kafka: str = "127.0.0.1:19092"
    topic: str = "crm.customer.updated"
    # Model registry and the model service
    mlflow_url: str = "http://127.0.0.1:5000"
    model_name: str = "churn-model"
    trials: int = 10
    prediction_url: str = "http://127.0.0.1:8101"
    # The scenario the simulated CRM exports from, and local scratch space for each run
    scenario_dir: Path = REPO_ROOT / "scenarios" / "acme_crm"
    work_dir: Path = LAB_DIR / "output" / "work"
    # Scheduler and quality gate
    every: int = 30  # seconds between two looks at the landing zone
    retries: int = 2  # extra attempts when a run fails for a technical reason (not a blocked gate)
    max_quarantine_pct: float = 1.0  # more bad rows than this in any table blocks the run
    max_shrink_pct: float = 5.0  # fewer customers than the last published run by more than this blocks it
    log_level: str = "INFO"
    log_format: str = "json"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
