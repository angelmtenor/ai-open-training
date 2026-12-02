"""Settings. Override with RAG_* environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = LAB_DIR.parents[2]


class Settings(BaseSettings):
    """Where documents, indexes and the embedding model live."""

    model_config = SettingsConfigDict(env_prefix="RAG_", env_file=".env", extra="ignore")

    scenarios_dir: Path = REPO_ROOT / "scenarios"
    output_dir: Path = LAB_DIR / "output"
    cache_dir: Path = LAB_DIR / ".cache"  # the embedding model is downloaded here once
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_threads: int = 4  # like LightGBM in module 04: "all CPU threads" can be far slower
    top_k: int = 4

    def index_dir(self, scenario: str) -> Path:
        """One folder per scenario: chunks.json and vectors.npy."""
        return self.output_dir / scenario


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
