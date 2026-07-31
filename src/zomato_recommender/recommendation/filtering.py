"""Candidate filtering and relaxation for restaurant recommendations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal

from zomato_recommender.models import Restaurant, UserPreferences
from zomato_recommender.recommendation.scoring import (
    ScoredRestaurant,
    budget_to_range,
    location_match_values,
    normalize_match_text,
    score_restaurant,
    sort_scored_restaurants,
)


logger = logging.getLogger(__name__)


FilterName = Literal["location", "minimum_rating", "cuisine", "budget", "additional_preferences"]


@dataclass(frozen=True)
class CandidateSelection:
    """Filtered, scored restaurant candidates plus relaxation metadata."""

    candidates: list[ScoredRestaurant]
    filters_relaxed: bool = False
    relaxed_filters: list[FilterName] = field(default_factory=list)

    @property
    def restaurants(self) -> list[Restaurant]:
        return [candidate.restaurant for candidate in self.candidates]


def matches_location(restaurant: Restaurant, location: str) -> bool:
    requested = normalize_match_text(location)
    return any(
        requested == candidate or requested in candidate or candidate in requested
        for candidate in location_match_values(restaurant)
    )


def matches_cuisine(restaurant: Restaurant, cuisines: list[str]) -> bool:
    if not cuisines:
        return True

    requested = [normalize_match_text(cuisine) for cuisine in cuisines]
    candidates = [normalize_match_text(cuisine) for cuisine in restaurant.cuisines]

    for requested_cuisine in requested:
        for candidate_cuisine in candidates:
            if requested_cuisine == candidate_cuisine:
                return True
            if requested_cuisine in candidate_cuisine or candidate_cuisine in requested_cuisine:
                return True

    return False


def matches_minimum_rating(restaurant: Restaurant, minimum_rating: float) -> bool:
    if minimum_rating <= 0:
        return True
    return restaurant.rating is not None and restaurant.rating >= minimum_rating


def matches_budget(restaurant: Restaurant, preferences: UserPreferences) -> bool:
    budget_range = budget_to_range(preferences.budget, preferences.max_cost)
    if budget_range is None:
        return True
    return budget_range.contains(restaurant.average_cost)


def matches_additional_preferences(restaurant: Restaurant, additional_preferences: str | None) -> bool:
    if not additional_preferences:
        return True

    scored = score_restaurant(
        restaurant,
        UserPreferences(
            location=restaurant.location,
            additional_preferences=additional_preferences,
        ),
    )
    return "additional preference match" in scored.reasons


def apply_filters(
    restaurants: list[Restaurant],
    preferences: UserPreferences,
    relaxed_filters: set[FilterName] | None = None,
) -> list[Restaurant]:
    """Apply structured filters in the documented Phase 2 order."""

    relaxed_filters = relaxed_filters or set()
    candidates = list(restaurants)
    logger.debug("filter_start input_count=%s relaxed=%s", len(candidates), sorted(relaxed_filters))

    if "location" not in relaxed_filters:
        candidates = [restaurant for restaurant in candidates if matches_location(restaurant, preferences.location)]
        logger.debug("filter_applied name=location output_count=%s", len(candidates))

    if "minimum_rating" not in relaxed_filters:
        candidates = [
            restaurant
            for restaurant in candidates
            if matches_minimum_rating(restaurant, preferences.minimum_rating)
        ]
        logger.debug("filter_applied name=minimum_rating output_count=%s", len(candidates))

    if "cuisine" not in relaxed_filters:
        candidates = [restaurant for restaurant in candidates if matches_cuisine(restaurant, preferences.cuisines)]
        logger.debug("filter_applied name=cuisine output_count=%s", len(candidates))

    if "budget" not in relaxed_filters:
        candidates = [restaurant for restaurant in candidates if matches_budget(restaurant, preferences)]
        logger.debug("filter_applied name=budget output_count=%s", len(candidates))

    if "additional_preferences" not in relaxed_filters:
        candidates = [
            restaurant
            for restaurant in candidates
            if matches_additional_preferences(restaurant, preferences.additional_preferences)
        ]
        logger.debug("filter_applied name=additional_preferences output_count=%s", len(candidates))

    return candidates


def select_candidates(
    restaurants: list[Restaurant],
    preferences: UserPreferences,
    limit: int | None = None,
    allow_relaxation: bool = True,
) -> CandidateSelection:
    """Filter, optionally relax, score, and sort restaurant candidates."""

    relaxed_filters: list[FilterName] = []
    logger.info(
        "candidate_selection_started restaurant_count=%s result_limit=%s",
        len(restaurants),
        limit,
    )
    filtered = apply_filters(restaurants, preferences)
    logger.info("candidate_selection_strict_completed candidate_count=%s", len(filtered))

    if allow_relaxation and not filtered:
        for filter_name in active_relaxation_order(preferences):
            relaxed_filters.append(filter_name)
            logger.info("filter_relaxation_applied relaxed_filters=%s", relaxed_filters)
            filtered = apply_filters(restaurants, preferences, set(relaxed_filters))
            logger.info("filter_relaxation_completed candidate_count=%s", len(filtered))
            if filtered:
                break

    scored = [score_restaurant(restaurant, preferences) for restaurant in filtered]
    sorted_candidates = sort_scored_restaurants(scored)

    if limit is not None:
        sorted_candidates = sorted_candidates[:limit]

    logger.info(
        "candidate_selection_completed candidate_count=%s filters_relaxed=%s relaxed_filters=%s",
        len(sorted_candidates),
        bool(relaxed_filters),
        relaxed_filters,
    )

    return CandidateSelection(
        candidates=sorted_candidates,
        filters_relaxed=bool(relaxed_filters),
        relaxed_filters=relaxed_filters,
    )


def active_relaxation_order(preferences: UserPreferences) -> list[FilterName]:
    """Return relaxation order for filters that are active in the request."""

    filters: list[FilterName] = []

    if preferences.additional_preferences:
        filters.append("additional_preferences")
    if preferences.cuisines:
        filters.append("cuisine")
    if preferences.budget or preferences.max_cost is not None:
        filters.append("budget")
    if preferences.minimum_rating > 0:
        filters.append("minimum_rating")

    return filters
