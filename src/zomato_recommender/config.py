"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None


if load_dotenv is not None:
    load_dotenv()


def _read_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default

    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc

    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")

    return value


def _read_log_level(name: str, default: str) -> str:
    raw_value = os.getenv(name, default).strip().upper()
    allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if raw_value not in allowed:
        raise ValueError(f"{name} must be one of: {', '.join(sorted(allowed))}")
    return raw_value


LLMProvider = Literal["openai", "groq", "gemini"]


def _read_provider(name: str, default: LLMProvider) -> LLMProvider:
    raw_value = os.getenv(name, default).strip().lower()
    if raw_value in {"openai", "groq", "gemini"}:
        return raw_value  # type: ignore[return-value]
    raise ValueError(f"{name} must be one of: openai, groq, gemini")


@dataclass(frozen=True)
class Settings:
    """Runtime settings for local development and deployment."""

    dataset_name: str = "ManikaSaini/zomato-restaurant-recommendation"
    cache_path: Path = Path(".cache/zomato_cleaned.json")
    llm_provider: LLMProvider = "openai"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.6-flash"
    max_llm_candidates: int = 15
    default_result_count: int = 5
    llm_timeout_seconds: int = 30
    log_level: str = "WARNING"

    def __post_init__(self) -> None:
        if not self.dataset_name.strip():
            raise ValueError("dataset_name must not be blank")
        if not self.active_model.strip():
            raise ValueError("active LLM model must not be blank")

    @property
    def llm_enabled(self) -> bool:
        return bool(self.active_api_key)

    @property
    def active_api_key(self) -> str | None:
        if self.llm_provider == "groq":
            return self.groq_api_key
        if self.llm_provider == "gemini":
            return self.gemini_api_key
        return self.openai_api_key

    @property
    def active_model(self) -> str:
        if self.llm_provider == "groq":
            return self.groq_model
        if self.llm_provider == "gemini":
            return self.gemini_model
        return self.openai_model

    @property
    def active_base_url(self) -> str | None:
        if self.llm_provider == "groq":
            return "https://api.groq.com/openai/v1"
        if self.llm_provider == "gemini":
            return "https://generativelanguage.googleapis.com/v1beta/openai/"
        return None


@lru_cache
def get_settings() -> Settings:
    """Build settings from environment variables."""

    return Settings(
        dataset_name=os.getenv(
            "DATASET_NAME",
            "ManikaSaini/zomato-restaurant-recommendation",
        ),
        cache_path=Path(os.getenv("CACHE_PATH", ".cache/zomato_cleaned.json")),
        llm_provider=_read_provider("LLM_PROVIDER", "openai"),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        groq_api_key=os.getenv("GROQ_API_KEY") or None,
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
        max_llm_candidates=_read_int("MAX_LLM_CANDIDATES", 15),
        default_result_count=_read_int("DEFAULT_RESULT_COUNT", 5),
        llm_timeout_seconds=_read_int("LLM_TIMEOUT_SECONDS", 30),
        log_level=_read_log_level("LOG_LEVEL", "WARNING"),
    )
