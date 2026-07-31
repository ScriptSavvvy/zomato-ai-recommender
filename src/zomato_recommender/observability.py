"""Logging setup for the recommendation application."""

from __future__ import annotations

import logging


LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s - %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Configure application logging with a concise default format."""

    normalized_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=normalized_level, format=LOG_FORMAT)
