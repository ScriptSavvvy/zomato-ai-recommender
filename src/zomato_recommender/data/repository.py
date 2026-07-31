"""Repository access over normalized restaurant records."""

from __future__ import annotations

from collections.abc import Iterable

from zomato_recommender.data.ingestion import load_restaurants
from zomato_recommender.models import Restaurant


class RestaurantRepository:
    """Read-only repository for normalized restaurant records."""

    def __init__(self, restaurants: Iterable[Restaurant] | None = None) -> None:
        self._restaurants = list(restaurants) if restaurants is not None else load_restaurants()

    def all(self) -> list[Restaurant]:
        """Return all normalized restaurants."""

        return list(self._restaurants)

    def count(self) -> int:
        """Return the number of available restaurants."""

        return len(self._restaurants)

    def locations(self) -> list[str]:
        """Return sorted known locations."""

        return sorted({restaurant.location for restaurant in self._restaurants if restaurant.location})

    def cuisines(self) -> list[str]:
        """Return sorted known cuisines."""

        cuisines = {
            cuisine
            for restaurant in self._restaurants
            for cuisine in restaurant.cuisines
            if cuisine
        }
        return sorted(cuisines)

    def sample(self, size: int = 5) -> list[Restaurant]:
        """Return a small deterministic sample for inspection."""

        if size < 1:
            return []
        return self._restaurants[:size]
