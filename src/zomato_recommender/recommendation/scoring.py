"""Deterministic restaurant scoring helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass

from zomato_recommender.models import BudgetLabel, Restaurant, UserPreferences


LOCATION_WEIGHT = 30.0
CUISINE_WEIGHT = 25.0
RATING_WEIGHT = 20.0
BUDGET_WEIGHT = 15.0
PREFERENCE_WEIGHT = 10.0


@dataclass(frozen=True)
class BudgetRange:
    """Numeric cost range derived from a budget label or explicit max cost."""

    minimum: float | None
    maximum: float | None

    def contains(self, cost: float | None) -> bool:
        if cost is None:
            return True
        if self.minimum is not None and cost < self.minimum:
            return False
        if self.maximum is not None and cost > self.maximum:
            return False
        return True


@dataclass(frozen=True)
class ScoredRestaurant:
    """Restaurant plus deterministic match score."""

    restaurant: Restaurant
    score: float
    reasons: list[str]


def budget_to_range(budget: BudgetLabel | None, max_cost: float | None = None) -> BudgetRange | None:
    """Convert budget input into a numeric range."""

    if max_cost is not None:
        return BudgetRange(minimum=None, maximum=max_cost)

    if budget == "low":
        return BudgetRange(minimum=None, maximum=500)
    if budget == "medium":
        return BudgetRange(minimum=501, maximum=1500)
    if budget == "high":
        return BudgetRange(minimum=1501, maximum=None)

    return None


def normalize_match_text(value: str) -> str:
    """Normalize text for case-insensitive matching."""

    return re.sub(r"\s+", " ", value.casefold()).strip()


def location_match_values(restaurant: Restaurant) -> list[str]:
    """Return normalized location-related values for matching."""

    values = [
        restaurant.location,
        str(restaurant.raw.get("location") or ""),
        str(restaurant.raw.get("listed_in(city)") or ""),
        str(restaurant.raw.get("city") or ""),
        str(restaurant.raw.get("address") or ""),
    ]
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = normalize_match_text(value)
        if text and text not in seen:
            normalized.append(text)
            seen.add(text)
    return normalized


def score_location(restaurant: Restaurant, preferences: UserPreferences) -> tuple[float, str | None]:
    requested = normalize_match_text(preferences.location)
    candidates = location_match_values(restaurant)

    if requested in candidates:
        return LOCATION_WEIGHT, "exact location match"
    if any(requested in candidate or candidate in requested for candidate in candidates):
        return LOCATION_WEIGHT * 0.75, "partial location match"
    return 0.0, None


def score_cuisine(restaurant: Restaurant, preferences: UserPreferences) -> tuple[float, str | None]:
    if not preferences.cuisines:
        return 0.0, None

    requested = [normalize_match_text(cuisine) for cuisine in preferences.cuisines]
    candidates = [normalize_match_text(cuisine) for cuisine in restaurant.cuisines]

    for requested_cuisine in requested:
        if requested_cuisine in candidates:
            return CUISINE_WEIGHT, "exact cuisine match"

    for requested_cuisine in requested:
        for candidate_cuisine in candidates:
            if requested_cuisine in candidate_cuisine or candidate_cuisine in requested_cuisine:
                return CUISINE_WEIGHT * 0.6, "partial cuisine match"

    return 0.0, None


def score_rating(restaurant: Restaurant, preferences: UserPreferences) -> tuple[float, str | None]:
    if restaurant.rating is None:
        return 0.0, None

    if preferences.minimum_rating and restaurant.rating < preferences.minimum_rating:
        return 0.0, None

    return (restaurant.rating / 5.0) * RATING_WEIGHT, "rating fit"


def score_budget(restaurant: Restaurant, preferences: UserPreferences) -> tuple[float, str | None]:
    budget_range = budget_to_range(preferences.budget, preferences.max_cost)
    if budget_range is None:
        return 0.0, None

    if restaurant.average_cost is None:
        return BUDGET_WEIGHT * 0.25, "cost unavailable"

    if budget_range.contains(restaurant.average_cost):
        return BUDGET_WEIGHT, "budget fit"

    return 0.0, None


def score_additional_preferences(
    restaurant: Restaurant,
    preferences: UserPreferences,
) -> tuple[float, str | None]:
    if not preferences.additional_preferences:
        return 0.0, None

    tokens = meaningful_tokens(preferences.additional_preferences)
    if not tokens:
        return 0.0, None

    haystack = normalize_match_text(
        " ".join(
            [
                restaurant.name,
                restaurant.location,
                restaurant.restaurant_type or "",
                " ".join(restaurant.cuisines),
                " ".join(restaurant.tags),
            ]
        )
    )
    matched = [token for token in tokens if token in haystack]
    if not matched:
        return 0.0, None

    score = min(PREFERENCE_WEIGHT, (len(matched) / len(tokens)) * PREFERENCE_WEIGHT)
    return score, "additional preference match"


def meaningful_tokens(value: str) -> list[str]:
    """Extract useful preference tokens from free text."""

    stop_words = {
        "and",
        "are",
        "for",
        "the",
        "with",
        "near",
        "want",
        "need",
        "good",
        "nice",
        "place",
    }
    tokens = re.findall(r"[a-z0-9]+", value.casefold())
    return [token for token in tokens if len(token) > 2 and token not in stop_words]


def score_restaurant(restaurant: Restaurant, preferences: UserPreferences) -> ScoredRestaurant:
    """Score one restaurant against user preferences."""

    score = 0.0
    reasons: list[str] = []

    for score_fn in (
        score_location,
        score_cuisine,
        score_rating,
        score_budget,
        score_additional_preferences,
    ):
        component_score, reason = score_fn(restaurant, preferences)
        score += component_score
        if reason:
            reasons.append(reason)

    return ScoredRestaurant(restaurant=restaurant, score=round(score, 4), reasons=reasons)


def sort_scored_restaurants(scored: list[ScoredRestaurant]) -> list[ScoredRestaurant]:
    """Sort candidates by score with stable, deterministic tie-breakers."""

    return sorted(
        scored,
        key=lambda item: (
            -item.score,
            -(item.restaurant.rating if item.restaurant.rating is not None else -1),
            -(item.restaurant.votes if item.restaurant.votes is not None else -1),
            item.restaurant.average_cost if item.restaurant.average_cost is not None else 10**9,
            item.restaurant.name.casefold(),
            item.restaurant.id,
        ),
    )
