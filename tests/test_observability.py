import logging

from zomato_recommender.config import Settings
from zomato_recommender.data.ingestion import load_restaurants_from_rows
from zomato_recommender.models import UserPreferences
from zomato_recommender.observability import configure_logging
from zomato_recommender.recommendation.engine import recommend_restaurants


def test_recommendation_flow_logs_lifecycle_without_user_free_text(caplog) -> None:
    restaurants = load_restaurants_from_rows(
        [
            {
                "Restaurant Name": "Pasta House",
                "City": "Bangalore",
                "Cuisines": "Italian",
                "Approx_Cost(for two people)": "900",
                "Rate": "4.5",
            }
        ]
    )
    secret_like_preference = "private phone 9999999999"
    preferences = UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        additional_preferences=secret_like_preference,
    )

    with caplog.at_level(logging.INFO):
        recommend_restaurants(restaurants, preferences, settings=Settings())

    log_text = caplog.text
    assert "recommendation_request_started" in log_text
    assert "candidate_selection_started" in log_text
    assert "recommendation_fallback_used" in log_text
    assert secret_like_preference not in log_text


def test_configure_logging_accepts_known_level() -> None:
    configure_logging("WARNING")
    assert logging.getLogger().getEffectiveLevel() <= logging.WARNING
