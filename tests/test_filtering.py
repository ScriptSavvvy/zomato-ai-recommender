from zomato_recommender.models import Restaurant, UserPreferences
from zomato_recommender.recommendation.filtering import (
    apply_filters,
    matches_cuisine,
    matches_location,
    matches_minimum_rating,
    select_candidates,
)


def make_restaurant(
    name: str,
    location: str,
    cuisines: list[str],
    cost: float | None,
    rating: float | None,
    votes: int | None = None,
    tags: list[str] | None = None,
    restaurant_type: str | None = None,
) -> Restaurant:
    return Restaurant(
        id=f"{name}-{location}".casefold().replace(" ", "-"),
        name=name,
        location=location,
        cuisines=cuisines,
        average_cost=cost,
        rating=rating,
        votes=votes,
        tags=tags or [],
        restaurant_type=restaurant_type,
    )


RESTAURANTS = [
    make_restaurant(
        "Pasta House",
        "Indiranagar, Bangalore",
        ["Italian", "Cafe"],
        1200,
        4.4,
        300,
        ["Family Friendly", "Quick Service"],
        "Casual Dining",
    ),
    make_restaurant("Budget Bites", "Bangalore", ["North Indian"], 350, 4.0, 200),
    make_restaurant("Dragon Bowl", "Delhi", ["Chinese"], 500, 3.9, 100),
    make_restaurant("Fine Table", "Bangalore", ["Italian"], 2500, 4.8, 50),
    make_restaurant("Unknown Cost Cafe", "Bangalore", ["Cafe"], None, 4.2, 25),
]


def test_location_matching_is_case_insensitive_and_partial() -> None:
    restaurant = RESTAURANTS[0]

    assert matches_location(restaurant, "bangalore")
    assert matches_location(restaurant, "INDIRANAGAR")


def test_location_matching_uses_raw_address_for_city_searches() -> None:
    restaurant = Restaurant(
        id="restaurant_address",
        name="Address Cafe",
        location="Banashankari",
        cuisines=["Cafe"],
        raw={"address": "21st Main Road, Banashankari, Bangalore"},
    )

    assert matches_location(restaurant, "Bangalore")


def test_cuisine_matching_supports_multiple_values_and_partial_matches() -> None:
    restaurant = RESTAURANTS[1]

    assert matches_cuisine(restaurant, ["Italian", "Indian"])
    assert matches_cuisine(restaurant, ["North Indian"])
    assert not matches_cuisine(restaurant, ["Japanese"])


def test_minimum_rating_filter_excludes_lower_or_missing_ratings() -> None:
    assert matches_minimum_rating(RESTAURANTS[0], 4.0)
    assert not matches_minimum_rating(RESTAURANTS[2], 4.0)
    assert not matches_minimum_rating(make_restaurant("No Rating", "Delhi", ["Cafe"], 100, None), 4.0)


def test_apply_filters_uses_location_rating_cuisine_budget_and_preferences() -> None:
    preferences = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisines=["Italian"],
        minimum_rating=4.0,
        additional_preferences="family quick",
    )

    candidates = apply_filters(RESTAURANTS, preferences)

    assert [restaurant.name for restaurant in candidates] == ["Pasta House"]


def test_select_candidates_sorts_by_score_and_respects_limit() -> None:
    preferences = UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        minimum_rating=4.0,
        result_count=1,
    )

    selection = select_candidates(RESTAURANTS, preferences, limit=preferences.result_count)

    assert [candidate.restaurant.name for candidate in selection.candidates] == ["Fine Table"]
    assert selection.candidates[0].score > 0
    assert not selection.filters_relaxed


def test_select_candidates_relaxes_filters_when_strict_results_are_empty() -> None:
    preferences = UserPreferences(
        location="Bangalore",
        budget="low",
        cuisines=["Sushi"],
        minimum_rating=4.0,
    )

    selection = select_candidates(RESTAURANTS, preferences)

    assert selection.filters_relaxed
    assert "cuisine" in selection.relaxed_filters
    assert selection.candidates


def test_missing_cost_can_remain_candidate_when_budget_is_requested() -> None:
    preferences = UserPreferences(
        location="Bangalore",
        budget="low",
        cuisines=["Cafe"],
        minimum_rating=4.0,
    )

    candidates = apply_filters(RESTAURANTS, preferences)

    assert [restaurant.name for restaurant in candidates] == ["Unknown Cost Cafe"]
