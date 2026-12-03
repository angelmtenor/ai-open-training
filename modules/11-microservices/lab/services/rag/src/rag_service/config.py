"""Settings, read from RAG_* environment variables (the same prefix as module 06's scripts)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from crm_rag.config import LAB_DIR as RAG_SCRIPTS_DIR
from crm_rag.config import Settings as IndexSettings
from pydantic_settings import BaseSettings, SettingsConfigDict

LAB_DIR = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    """Where the indexes are, which scenarios to serve, and how to reach the LLM gateway."""

    model_config = SettingsConfigDict(env_prefix="RAG_", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8102
    # The "vectors" store of module 09: files on rung 2, Qdrant from module 12. Only this service touches it.
    output_dir: Path = LAB_DIR / "output" / "indexes"
    qdrant_url: str = ""  # e.g. http://qdrant:6333; empty = the files above
    prompt_path: Path = RAG_SCRIPTS_DIR / "prompts" / "answer.md"  # module 06's answer prompt
    cache_dir: Path = LAB_DIR / ".cache"  # the embedding model, downloaded once by the index job
    scenarios: list[str] = ["acme_crm", "course_docs"]
    top_k: int = 4
    gateway_url: str = "http://127.0.0.1:8103"
    gateway_timeout: float = 50.0  # module 09: rag -> llm-gateway, 50 s
    llm_model: str = "default"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["text", "json"] = "json"

    def index_settings(self) -> IndexSettings:
        """Module 06's settings, pointed at this service's own folders."""
        return IndexSettings(output_dir=self.output_dir, cache_dir=self.cache_dir, top_k=self.top_k)


@lru_cache
def get_settings() -> Settings:
    """Return the settings, loaded once per process."""
    return Settings()
