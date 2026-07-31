"""Prompt construction for grounded LLM restaurant ranking."""

from __future__ import annotations

import json

from zomato_recommender.models import Restaurant, UserPreferences
from zomato_recommender.recommendation.scoring import ScoredRestaurant


def restaurant_prompt_payload(candidate: ScoredRestaurant) -> dict[str, object]:
    """Create the compact restaurant payload sent to the LLM."""

    restaurant = candidate.restaurant
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "location": restaurant.location,
        "cuisines": restaurant.cuisines,
        "rating": restaurant.rating,
        "average_cost": restaurant.average_cost,
        "votes": restaurant.votes,
        "restaurant_type": restaurant.restaurant_type,
        "tags": restaurant.tags,
        "deterministic_score": candidate.score,
        "match_reasons": candidate.reasons,
    }


def build_recommendation_prompt(
    preferences: UserPreferences,
    candidates: list[ScoredRestaurant],
) -> str:
    """Build a grounded prompt for LLM ranking and explanation."""

    user_payload = {
        "location": preferences.location,
        "budget": preferences.budget,
        "max_cost": preferences.max_cost,
        "cuisines": preferences.cuisines,
        "minimum_rating": preferences.minimum_rating,
        "additional_preferences": preferences.additional_preferences,
        "result_count": preferences.result_count,
    }
    candidate_payload = [restaurant_prompt_payload(candidate) for candidate in candidates]

    return "\n".join(
        [
            "You are a restaurant recommendation assistant.",
            "Rank restaurants only from the provided candidate data.",
            "Do not invent restaurants, ratings, costs, locations, availability, addresses, or features.",
            "Return valid JSON only, with this exact top-level shape:",
            '{"recommendations": [...], "summary": "short summary"}',
            "",
            "Each recommendation must include:",
            "restaurant_id, rank, name, cuisine, rating, estimated_cost, location, explanation",
            "",
            "User preferences:",
            json.dumps(user_payload, ensure_ascii=True, indent=2),
            "",
            "Candidate restaurants:",
            json.dumps(candidate_payload, ensure_ascii=True, indent=2),
        ]
    )


def build_json_repair_prompt(invalid_response: str) -> str:
    """Build a compact repair prompt for malformed LLM JSON."""

    return "\n".join(
        [
            "Convert the following response into valid JSON only.",
            "Use the schema: {\"recommendations\": [...], \"summary\": \"short summary\"}",
            "Do not add new restaurant data.",
            "",
            invalid_response,
        ]
    )
