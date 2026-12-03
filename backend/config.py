"""
Backend configuration and ranking weight loader for Case & Precedent Finder Assistant.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CONFIG_DIR = ROOT_DIR / "config"

load_dotenv(ROOT_DIR / ".env")


class Settings:
    """Application runtime settings sourced from environment variables."""

    def __init__(self) -> None:
        self.llm_mode: str = os.getenv("LLM_MODE", "mock").strip().lower()
        self.llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
        self.openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        self.anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "").strip()
        self.anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip()
        self.embedding_backend: str = os.getenv("EMBEDDING_BACKEND", "tfidf").strip().lower()
        self.embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip()
        self.backend_host: str = os.getenv("BACKEND_HOST", "0.0.0.0").strip()
        self.backend_port: int = int(os.getenv("BACKEND_PORT", "8000"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()


@lru_cache(maxsize=1)
def get_ranking_config() -> dict[str, Any]:
    """Load hybrid ranking weights and guardrail thresholds from JSON config."""
    config_path = CONFIG_DIR / "ranking_weights.json"
    with config_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)
