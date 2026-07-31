import argparse

import pytest

from zomato_recommender.config import Settings
from zomato_recommender.models import Recommendation, RecommendationResponse
from zomato_recommender.presentation.cli import (
    format_recommendation_response,
    parse_cuisines,
    preferences_from_args,
)


def test_parse_cuisines_accepts_repeated_and_comma_separated_values() -> None:
    assert parse_cuisines(["Italian, Chinese", "italian", "Cafe"]) == [
        "Italian",
        "Chinese",
        "Cafe",
    ]


def test_preferences_from_args_builds_valid_user_preferences() -> None:
    args = argparse.Namespace(
        location="Bangalore",
        budget="medium",
        max_cost=None,
        cuisine=["Italian, Cafe"],
        minimum_rating=4.0,
        preferences="family friendly",
        results=3,
        no_interactive=True,
    )

    preferences = preferences_from_args(args, Settings())

    assert preferences.location == "Bangalore"
    assert preferences.budget == "medium"
    assert preferences.cuisines == ["Italian", "Cafe"]
    assert preferences.minimum_rating == 4.0
    assert preferences.additional_preferences == "family friendly"
    assert preferences.result_count == 3


def test_preferences_from_args_requires_location_in_non_interactive_mode() -> None:
    args = argparse.Namespace(
        location=None,
        budget=None,
        max_cost=None,
        cuisine=[],
        minimum_rating=0,
        preferences=None,
        results=None,
        no_interactive=True,
    )

    with pytest.raises(ValueError):
        preferences_from_args(args, Settings())


def test_format_recommendation_response_includes_notes_and_restaurant_fields() -> None:
    response = RecommendationResponse(
        recommendations=[
            Recommendation(
                restaurant_id="restaurant_1",
                rank=1,
                name="Pasta House",
                cuisine="Italian",
                rating=4.3,
                estimated_cost=900,
                location="Bangalore",
                explanation="Matches the requested cuisine and budget.",
            )
        ],
        summary="Best available match.",
        filters_relaxed=True,
        fallback_used=True,
    )

    output = format_recommendation_response(response)

    assert "No exact matches" in output
    assert "AI ranking is unavailable" in output
    assert "Pasta House" in output
    assert "Rating: 4.3 | Cost for two: 900" in output
    assert "Matches the requested cuisine and budget." in output


def test_format_recommendation_response_handles_empty_results() -> None:
    output = format_recommendation_response(
        RecommendationResponse(
            recommendations=[],
            summary="No restaurants matched these preferences.",
            fallback_used=True,
        )
    )

    assert "No restaurants matched these preferences." in output
