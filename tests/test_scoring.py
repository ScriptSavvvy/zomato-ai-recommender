import pytest

from zomato_recommender.models import Restaurant, UserPreferences
from zomato_recommender.recommendation.scoring import (
    BudgetRange,
    budget_to_range,
    score_restaurant,
    sort_scored_restaurants,
)


def make_restaurant(
    name: str,
    rating: float | None = 4.0,
    votes: int | None = 10,
    cost: float | None = 800,
) -> Restaurant:
    return Restaurant(
        id=name.casefold().replace(" ", "-"),
        name=name,
        location="Bangalore",
        cuisines=["Italian", "Cafe"],
        average_cost=cost,
        rating=rating,
        votes=votes,
        tags=["Family Friendly"],
        restaurant_type="Casual Dining",
    )


def test_budget_labels_map_to_expected_ranges() -> None:
    assert budget_to_range("low") == BudgetRange(minimum=None, maximum=500)
    assert budget_to_range("medium") == BudgetRange(minimum=501, maximum=1500)
    assert budget_to_range("high") == BudgetRange(minimum=1501, maximum=None)
    assert budget_to_range(None) is None


def test_explicit_max_cost_overrides_budget_label() -> None:
    assert budget_to_range("high", max_cost=700) == BudgetRange(minimum=None, maximum=700)


def test_user_preferences_validate_rating_result_count_and_max_cost() -> None:
    with pytest.raises(ValueError):
        UserPreferences(location="Bangalore", minimum_rating=6)

    with pytest.raises(ValueError):
        UserPreferences(location="Bangalore", result_count=0)

    with pytest.raises(ValueError):
        UserPreferences(location="Bangalore", max_cost=-1)


def test_score_restaurant_rewards_matching_signals() -> None:
    restaurant = make_restaurant("Pasta House", rating=4.5, votes=100, cost=900)
    preferences = UserPreferences(
        location="bangalore",
        budget="medium",
        cuisines=["italian"],
        minimum_rating=4.0,
        additional_preferences="family friendly",
    )

    scored = score_restaurant(restaurant, preferences)

    assert scored.score == 98.0
    assert scored.reasons == [
        "exact location match",
        "exact cuisine match",
        "rating fit",
        "budget fit",
        "additional preference match",
    ]


def test_score_restaurant_uses_raw_address_for_partial_city_match() -> None:
    restaurant = Restaurant(
        id="restaurant_address",
        name="Address Cafe",
        location="Banashankari",
        cuisines=["Cafe"],
        rating=4.0,
        raw={"address": "21st Main Road, Banashankari, Bangalore"},
    )
    preferences = UserPreferences(location="Bangalore")

    scored = score_restaurant(restaurant, preferences)

    assert "partial location match" in scored.reasons


def test_sort_scored_restaurants_uses_rating_and_votes_as_tie_breakers() -> None:
    preferences = UserPreferences(location="Bangalore")
    lower_confidence = score_restaurant(make_restaurant("Alpha", rating=4.2, votes=10), preferences)
    higher_confidence = score_restaurant(make_restaurant("Beta", rating=4.2, votes=50), preferences)

    sorted_items = sort_scored_restaurants([lower_confidence, higher_confidence])

    assert [item.restaurant.name for item in sorted_items] == ["Beta", "Alpha"]
