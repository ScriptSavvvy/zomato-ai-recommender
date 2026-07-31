"""Recommendation engine orchestration for deterministic and LLM ranking."""

from __future__ import annotations

import json
import logging
import re

from pydantic import ValidationError

from zomato_recommender.config import Settings, get_settings
from zomato_recommender.models import Recommendation, RecommendationResponse, Restaurant, UserPreferences
from zomato_recommender.recommendation.filtering import CandidateSelection, select_candidates
from zomato_recommender.recommendation.llm_client import LLMClient, LLMError, OpenAILLMClient
from zomato_recommender.recommendation.prompt_builder import (
    build_json_repair_prompt,
    build_recommendation_prompt,
)
from zomato_recommender.recommendation.scoring import ScoredRestaurant


logger = logging.getLogger(__name__)


class RecommendationEngineError(RuntimeError):
    """Raised when recommendation generation cannot proceed."""


def recommend_restaurants(
    restaurants: list[Restaurant],
    preferences: UserPreferences,
    settings: Settings | None = None,
    llm_client: LLMClient | None = None,
) -> RecommendationResponse:
    """Return recommendations using LLM ranking when possible, otherwise fallback."""

    settings = settings or get_settings()
    logger.info(
        "recommendation_request_started result_count=%s llm_enabled=%s",
        preferences.result_count,
        settings.llm_enabled,
    )
    selection = select_candidates(
        restaurants,
        preferences,
        limit=settings.max_llm_candidates,
        allow_relaxation=True,
    )

    if not selection.candidates:
        logger.info("recommendation_no_candidates filters_relaxed=%s", selection.filters_relaxed)
        return RecommendationResponse(
            recommendations=[],
            summary="No restaurants matched these preferences. Try a different location, cuisine, budget, or rating.",
            filters_relaxed=selection.filters_relaxed,
            fallback_used=True,
        )

    if llm_client is None and settings.llm_enabled:
        try:
            llm_client = OpenAILLMClient(settings)
        except LLMError:
            logger.warning("llm_client_initialization_failed fallback_used=true")
            llm_client = None

    if llm_client is None:
        logger.info("recommendation_fallback_used reason=no_llm_client")
        return deterministic_response(selection, preferences, fallback_used=True)

    prompt = build_recommendation_prompt(preferences, selection.candidates)

    raw_response: str | None = None

    try:
        logger.info("llm_request_started candidate_count=%s", len(selection.candidates))
        raw_response = llm_client.complete_json(prompt)
        response = parse_llm_recommendation_response(raw_response, selection, preferences)
        logger.info("llm_request_completed recommendation_count=%s", len(response.recommendations))
        return response
    except LLMError:
        logger.warning("llm_request_failed fallback_used=true")
        return deterministic_response(selection, preferences, fallback_used=True)
    except (ValueError, ValidationError, json.JSONDecodeError):
        try:
            if raw_response is None:
                raise ValueError("No LLM response available to repair")
            logger.warning("llm_response_invalid repair_attempted=true")
            repaired = llm_client.complete_json(build_json_repair_prompt(raw_response))
            response = parse_llm_recommendation_response(repaired, selection, preferences)
            logger.info("llm_response_repair_completed recommendation_count=%s", len(response.recommendations))
            return response
        except Exception:
            logger.warning("llm_response_repair_failed fallback_used=true")
            return deterministic_response(selection, preferences, fallback_used=True)


def parse_llm_recommendation_response(
    raw_response: str,
    selection: CandidateSelection,
    preferences: UserPreferences,
) -> RecommendationResponse:
    """Parse, validate, and canonicalize an LLM recommendation response."""

    payload = parse_json_object(raw_response)
    raw_items = payload.get("recommendations")
    if not isinstance(raw_items, list):
        raise ValueError("LLM response must contain a recommendations list")

    by_id = {candidate.restaurant.id: candidate for candidate in selection.candidates}
    recommendations: list[Recommendation] = []
    seen_ids: set[str] = set()

    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            continue

        restaurant_id = str(raw_item.get("restaurant_id") or "").strip()
        candidate = by_id.get(restaurant_id)
        if candidate is None or restaurant_id in seen_ids:
            continue

        restaurant = candidate.restaurant
        explanation = str(raw_item.get("explanation") or "").strip()
        if not explanation:
            explanation = fallback_explanation(candidate, preferences)

        recommendations.append(
            Recommendation(
                restaurant_id=restaurant.id,
                rank=len(recommendations) + 1,
                name=restaurant.name,
                cuisine=", ".join(restaurant.cuisines),
                rating=restaurant.rating,
                estimated_cost=restaurant.average_cost,
                location=restaurant.location,
                explanation=limit_text(explanation, 280),
            )
        )
        seen_ids.add(restaurant_id)

        if len(recommendations) >= preferences.result_count:
            break

    if not recommendations:
        raise ValueError("No valid LLM recommendations remained after validation")

    if len(recommendations) < min(preferences.result_count, len(selection.candidates)):
        recommendations = fill_missing_recommendations(recommendations, selection, preferences)

    summary = payload.get("summary")
    if summary is not None:
        summary = limit_text(str(summary).strip(), 300) or None

    return RecommendationResponse(
        recommendations=recommendations,
        summary=summary,
        filters_relaxed=selection.filters_relaxed,
        fallback_used=False,
    )


def parse_json_object(raw_response: str) -> dict[str, object]:
    """Parse a JSON object, allowing minor markdown fence wrapping."""

    text = raw_response.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("LLM response must be a JSON object")
    return payload


def deterministic_response(
    selection: CandidateSelection,
    preferences: UserPreferences,
    fallback_used: bool,
) -> RecommendationResponse:
    """Build recommendations directly from deterministic candidate scores."""

    recommendations = [
        recommendation_from_candidate(candidate, index + 1, preferences)
        for index, candidate in enumerate(selection.candidates[: preferences.result_count])
    ]

    summary = (
        "AI explanations are unavailable right now, so these results are ranked using structured restaurant data."
        if fallback_used
        else "These restaurants best match the structured preferences."
    )

    return RecommendationResponse(
        recommendations=recommendations,
        summary=summary,
        filters_relaxed=selection.filters_relaxed,
        fallback_used=fallback_used,
    )


def recommendation_from_candidate(
    candidate: ScoredRestaurant,
    rank: int,
    preferences: UserPreferences,
) -> Recommendation:
    """Convert a deterministic candidate into a final recommendation."""

    restaurant = candidate.restaurant
    return Recommendation(
        restaurant_id=restaurant.id,
        rank=rank,
        name=restaurant.name,
        cuisine=", ".join(restaurant.cuisines),
        rating=restaurant.rating,
        estimated_cost=restaurant.average_cost,
        location=restaurant.location,
        explanation=fallback_explanation(candidate, preferences),
    )


def fallback_explanation(candidate: ScoredRestaurant, preferences: UserPreferences) -> str:
    """Create a concise deterministic explanation from match reasons."""

    restaurant = candidate.restaurant
    reasons = candidate.reasons or ["available restaurant data"]
    preference_bits = []
    if preferences.cuisines:
        preference_bits.append("cuisine")
    if preferences.budget or preferences.max_cost is not None:
        preference_bits.append("budget")
    if preferences.minimum_rating > 0:
        preference_bits.append("rating")

    target = ", ".join(preference_bits) if preference_bits else "request"
    return (
        f"{restaurant.name} is a strong candidate for the {target} because it has "
        f"{', '.join(reasons)}."
    )


def fill_missing_recommendations(
    recommendations: list[Recommendation],
    selection: CandidateSelection,
    preferences: UserPreferences,
) -> list[Recommendation]:
    """Fill short LLM responses with deterministic candidates."""

    seen_ids = {recommendation.restaurant_id for recommendation in recommendations}

    for candidate in selection.candidates:
        if candidate.restaurant.id in seen_ids:
            continue
        recommendations.append(
            recommendation_from_candidate(candidate, len(recommendations) + 1, preferences)
        )
        seen_ids.add(candidate.restaurant.id)
        if len(recommendations) >= preferences.result_count:
            break

    return recommendations


def limit_text(value: str, limit: int) -> str:
    """Clamp model text to a display-safe length."""

    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."
