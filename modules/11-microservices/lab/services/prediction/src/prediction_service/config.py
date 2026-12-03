"""Settings, read from PREDICTION_* environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

HERE = Path(__file__).resolve()
# Defaults for running from the repo. Installed in an image, the file sits elsewhere: the image's
# environment sets the real paths (PREDICTION_MODEL_DIR, PREDICTION_SCENARIO_DIR).
LAB_DIR = HERE.parents[min(4, len(HERE.parents) - 1)]
REPO_ROOT = LAB_DIR.parents[min(2, len(LAB_DIR.parents) - 1)]


class Settings(BaseSettings):
    """Where the model bundle is and where to listen."""

    model_config = SettingsConfigDict(env_prefix="PREDICTION_", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8101
    # The "models" store of module 09: this service alone reads and writes it.
    model_dir: Path = LAB_DIR / "output" / "models"
    # The training job runs module 03's pipeline over the scenario into a scratch lake, then trains on gold.
    scenario_dir: Path = REPO_ROOT / "scenarios" / "acme_crm"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "json"

    @property
    def model_path(self) -> Path:
        """The bundle the training job writes and the service loads."""
        return self.model_dir / "churn_model.joblib"

    @property
    def reference_path(self) -> Path:
        """The training data's feature distribution, for drift monitoring (module 14)."""
        return self.model_dir / "reference.json"

    @property
    def lake_dir(self) -> Path:
        """Where the training job builds bronze, silver and gold."""
        return self.model_dir / "lake"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
