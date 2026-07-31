import json

from zomato_recommender.config import Settings
from zomato_recommender.models import Restaurant, UserPreferences
from zomato_recommender.recommendation.engine import (
    parse_llm_recommendation_response,
    recommend_restaurants,
)
from zomato_recommender.recommendation.filtering import select_candidates
from zomato_recommender.recommendation.llm_client import LLMError


class FakeLLMClient:
    def __init__(self, responses: list[str] | None = None, error: Exception | None = None) -> None:
        self.responses = responses or []
        self.error = error
        self.prompts: list[str] = []

    def complete_json(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        return self.responses.pop(0)


def make_restaurant(
    restaurant_id: str,
    name: str,
    location: str = "Bangalore",
    cuisines: list[str] | None = None,
    cost: float | None = 900,
    rating: float | None = 4.3,
    votes: int | None = 100,
) -> Restaurant:
    return Restaurant(
        id=restaurant_id,
        name=name,
        location=location,
        cuisines=cuisines or ["Italian"],
        average_cost=cost,
        rating=rating,
        votes=votes,
    )


RESTAURANTS = [
    make_restaurant("restaurant_1", "Pasta House", rating=4.5, votes=100),
    make_restaurant("restaurant_2", "Cafe Roma", rating=4.2, votes=300),
    make_restaurant("restaurant_3", "Budget Bites", cuisines=["North Indian"], cost=400, rating=4.0),
]


def settings() -> Settings:
    return Settings(max_llm_candidates=5, default_result_count=3)


def preferences() -> UserPreferences:
    return UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisines=["Italian"],
        minimum_rating=4.0,
        result_count=2,
    )


def test_parse_llm_response_canonicalizes_dataset_values() -> None:
    selection = select_candidates(RESTAURANTS, preferences(), limit=5)
    raw_response = json.dumps(
        {
            "recommendations": [
                {
                    "restaurant_id": "restaurant_1",
                    "rank": 99,
                    "name": "Wrong Name",
                    "cuisine": "Invented",
                    "rating": 5.0,
                    "estimated_cost": 1,
                    "location": "Invented",
                    "explanation": "Great fit for Italian food.",
                }
            ],
            "summary": "Best Italian options.",
        }
    )

    response = parse_llm_recommendation_response(raw_response, selection, preferences())

    assert response.recommendations[0].rank == 1
    assert response.recommendations[0].name == "Pasta House"
    assert response.recommendations[0].cuisine == "Italian"
    assert response.recommendations[0].rating == 4.5
    assert response.recommendations[0].estimated_cost == 900
    assert response.summary == "Best Italian options."
    assert not response.fallback_used


def test_parser_rejects_hallucinated_ids_when_no_valid_items_remain() -> None:
    selection = select_candidates(RESTAURANTS, preferences(), limit=5)
    raw_response = json.dumps(
        {
            "recommendations": [
                {
                    "restaurant_id": "fake_id",
                    "rank": 1,
                    "explanation": "Made up.",
                }
            ]
        }
    )

    try:
        parse_llm_recommendation_response(raw_response, selection, preferences())
    except ValueError as exc:
        assert "No valid LLM recommendations" in str(exc)
    else:
        raise AssertionError("Expected hallucinated-only response to fail")


def test_engine_returns_llm_recommendations_for_valid_response() -> None:
    client = FakeLLMClient(
        [
            json.dumps(
                {
                    "recommendations": [
                        {"restaurant_id": "restaurant_2", "rank": 1, "explanation": "Good match."},
                        {"restaurant_id": "restaurant_1", "rank": 2, "explanation": "Also fits."},
                    ],
                    "summary": "Two good Italian options.",
                }
            )
        ]
    )

    response = recommend_restaurants(RESTAURANTS, preferences(), settings(), client)

    assert [item.restaurant_id for item in response.recommendations] == [
        "restaurant_2",
        "restaurant_1",
    ]
    assert response.summary == "Two good Italian options."
    assert not response.fallback_used
    assert len(client.prompts) == 1


def test_engine_repairs_malformed_llm_json_once() -> None:
    client = FakeLLMClient(
        [
            "not json",
            json.dumps(
                {
                    "recommendations": [
                        {"restaurant_id": "restaurant_1", "rank": 1, "explanation": "Repaired."}
                    ],
                    "summary": "Repaired response.",
                }
            ),
        ]
    )

    response = recommend_restaurants(RESTAURANTS, preferences(), settings(), client)

    assert response.recommendations[0].restaurant_id == "restaurant_1"
    assert response.summary == "Repaired response."
    assert not response.fallback_used
    assert len(client.prompts) == 2


def test_engine_falls_back_when_llm_raises_error() -> None:
    client = FakeLLMClient(error=LLMError("timeout"))

    response = recommend_restaurants(RESTAURANTS, preferences(), settings(), client)

    assert response.fallback_used
    assert response.recommendations
    assert "structured restaurant data" in (response.summary or "")


def test_engine_returns_empty_response_when_no_candidates_exist() -> None:
    prefs = UserPreferences(location="Nowhere", cuisines=["Sushi"], minimum_rating=5.0)

    response = recommend_restaurants(RESTAURANTS, prefs, settings(), FakeLLMClient())

    assert response.fallback_used
    assert response.recommendations == []
    assert "No restaurants matched" in (response.summary or "")
