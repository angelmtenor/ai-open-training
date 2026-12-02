"""Settings. Override with CHURN_* environment variables."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Paths and the time split."""

    model_config = SettingsConfigDict(env_prefix="CHURN_", env_file=".env", extra="ignore")

    gold_path: Path = LAB_DIR / "data" / "gold" / "customer_360.parquet"
    raw_dir: Path = LAB_DIR.parents[2] / "scenarios" / "acme_crm" / "data" / "raw"
    output_dir: Path = LAB_DIR / "output"
    # Three past snapshots stacked = 3x more training rows. Each label window ends before the test date.
    train_snapshots: list[date] = [date(2025, 6, 30), date(2025, 9, 30), date(2025, 12, 31)]
    test_snapshot: date = date(2026, 6, 30)
    top_k_share: float = 0.10  # customer success can call the top 10% riskiest customers
    n_trials: int = 40  # Optuna tuning trials (each one = a 5-fold cross-validation)
    seed: int = 42

    @property
    def model_path(self) -> Path:
        """Where the trained model bundle is saved."""
        return self.output_dir / "churn_model.joblib"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
