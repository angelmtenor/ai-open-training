"""Settings. Override with DOCS_* environment variables or the .env file."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = LAB_DIR.parents[2]


class Settings(BaseSettings):
    """Where the documents are, and when a field needs a person."""

    model_config = SettingsConfigDict(env_prefix="DOCS_", env_file=".env", extra="ignore")

    golden: Path = LAB_DIR / "golden" / "documents.yaml"
    output_dir: Path = LAB_DIR / "output"
    crm_dir: Path = REPO_ROOT / "scenarios" / "acme_crm" / "data" / "raw"
    review_below: float = 0.95  # a field below this confidence goes to a person
    as_of: date = date(2026, 12, 31)  # "today" for the date checks: fixed, so results do not change over time

    @property
    def documents_dir(self) -> Path:
        """Where `make documents` writes the PDFs."""
        return self.output_dir / "documents"
