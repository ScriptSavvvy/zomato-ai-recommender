"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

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


@dataclass(frozen=True)
class Settings:
    """Runtime settings for local development and deployment."""

    dataset_name: str = "ManikaSaini/zomato-restaurant-recommendation"
    cache_path: Path = Path(".cache/zomato_cleaned.json")
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    max_llm_candidates: int = 15
    default_result_count: int = 5
    llm_timeout_seconds: int = 30
    log_level: str = "WARNING"

    def __post_init__(self) -> None:
        if not self.dataset_name.strip():
            raise ValueError("dataset_name must not be blank")
        if not self.openai_model.strip():
            raise ValueError("openai_model must not be blank")

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    """Build settings from environment variables."""

    return Settings(
        dataset_name=os.getenv(
            "DATASET_NAME",
            "ManikaSaini/zomato-restaurant-recommendation",
        ),
        cache_path=Path(os.getenv("CACHE_PATH", ".cache/zomato_cleaned.json")),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        max_llm_candidates=_read_int("MAX_LLM_CANDIDATES", 15),
        default_result_count=_read_int("DEFAULT_RESULT_COUNT", 5),
        llm_timeout_seconds=_read_int("LLM_TIMEOUT_SECONDS", 30),
        log_level=_read_log_level("LOG_LEVEL", "WARNING"),
    )
