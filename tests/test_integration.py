import json
from pathlib import Path

from zomato_recommender.config import Settings
from zomato_recommender.data.ingestion import load_restaurants_from_rows
from zomato_recommender.models import UserPreferences
from zomato_recommender.recommendation.engine import recommend_restaurants


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "restaurants_sample.json"


def load_fixture_restaurants():
    rows = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return load_restaurants_from_rows(rows)


def test_end_to_end_recommendation_flow_with_fixture_data() -> None:
    restaurants = load_fixture_restaurants()
    preferences = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisines=["Italian"],
        minimum_rating=4.0,
        additional_preferences="family friendly",
        result_count=2,
    )

    response = recommend_restaurants(
        restaurants,
        preferences,
        settings=Settings(max_llm_candidates=5, default_result_count=2),
    )

    assert response.fallback_used
    assert not response.filters_relaxed
    assert [recommendation.name for recommendation in response.recommendations] == [
        "Pasta House",
        "Cafe Roma",
    ]
    assert response.recommendations[0].rating == 4.5
    assert "structured restaurant data" in (response.summary or "")


def test_end_to_end_no_result_flow_with_fixture_data() -> None:
    restaurants = load_fixture_restaurants()
    preferences = UserPreferences(
        location="Nowhere",
        cuisines=["Sushi"],
        minimum_rating=5.0,
    )

    response = recommend_restaurants(
        restaurants,
        preferences,
        settings=Settings(max_llm_candidates=5),
    )

    assert response.fallback_used
    assert response.recommendations == []
    assert "No restaurants matched" in (response.summary or "")
