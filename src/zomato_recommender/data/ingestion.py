"""Dataset loading and cache support for restaurant records."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from zomato_recommender.config import Settings, get_settings
from zomato_recommender.data.normalization import normalize_restaurant_rows
from zomato_recommender.models import Restaurant


logger = logging.getLogger(__name__)


class DatasetLoadError(RuntimeError):
    """Raised when restaurant data cannot be loaded."""


def load_raw_dataset(dataset_name: str) -> list[dict[str, Any]]:
    """Load raw restaurant rows from Hugging Face datasets."""

    logger.info("dataset_load_started source=huggingface dataset=%s", dataset_name)

    try:
        from datasets import load_dataset
    except ModuleNotFoundError as exc:
        raise DatasetLoadError(
            "The 'datasets' package is required to load from Hugging Face. "
            "Install project dependencies with 'pip install -r requirements.txt'."
        ) from exc

    try:
        dataset = load_dataset(dataset_name)
    except Exception as exc:
        raise DatasetLoadError(f"Could not load dataset '{dataset_name}'") from exc

    split_name = "train" if "train" in dataset else next(iter(dataset.keys()), None)
    if split_name is None:
        raise DatasetLoadError(f"Dataset '{dataset_name}' has no available splits")

    rows = [dict(row) for row in dataset[split_name]]
    logger.info("dataset_load_completed source=huggingface split=%s row_count=%s", split_name, len(rows))
    return rows


def load_restaurants_from_rows(rows: Iterable[Mapping[str, Any]]) -> list[Restaurant]:
    """Normalize raw rows supplied by tests or alternate sources."""

    raw_rows = list(rows)
    restaurants = normalize_restaurant_rows(raw_rows)
    logger.info(
        "restaurant_normalization_completed raw_count=%s cleaned_count=%s",
        len(raw_rows),
        len(restaurants),
    )
    return restaurants


def load_restaurants(settings: Settings | None = None, use_cache: bool = True) -> list[Restaurant]:
    """Load normalized restaurant records from cache or Hugging Face."""

    settings = settings or get_settings()

    if use_cache and settings.cache_path.exists():
        logger.info("restaurant_cache_load_started path=%s", settings.cache_path)
        return load_restaurants_from_cache(settings.cache_path)

    rows = load_raw_dataset(settings.dataset_name)
    restaurants = load_restaurants_from_rows(rows)

    if use_cache:
        save_restaurants_to_cache(restaurants, settings.cache_path)

    return restaurants


def save_restaurants_to_cache(restaurants: list[Restaurant], cache_path: Path) -> None:
    """Persist normalized restaurants to a JSON cache file."""

    logger.info("restaurant_cache_save_started path=%s record_count=%s", cache_path, len(restaurants))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [restaurant.model_dump(mode="json") for restaurant in restaurants]
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    logger.info("restaurant_cache_save_completed path=%s record_count=%s", cache_path, len(restaurants))


def load_restaurants_from_cache(cache_path: Path) -> list[Restaurant]:
    """Load normalized restaurants from a JSON cache file."""

    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DatasetLoadError(f"Could not read restaurant cache at '{cache_path}'") from exc

    if not isinstance(payload, list):
        raise DatasetLoadError(f"Restaurant cache at '{cache_path}' must contain a list")

    restaurants = [Restaurant.model_validate(item) for item in payload]
    logger.info("restaurant_cache_load_completed path=%s record_count=%s", cache_path, len(restaurants))
    return restaurants
