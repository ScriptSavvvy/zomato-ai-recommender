from pathlib import Path

from zomato_recommender.data.ingestion import (
    load_restaurants_from_cache,
    load_restaurants_from_rows,
    save_restaurants_to_cache,
)
from zomato_recommender.data.repository import RestaurantRepository


RAW_ROWS = [
    {
        "Restaurant Name": "Pasta House",
        "City": "Bangalore",
        "Cuisines": "Italian, Cafe",
        "Approx_Cost(for two people)": "₹1,200",
        "Rate": "4.2/5",
        "Votes": "1,234",
    },
    {
        "Restaurant Name": "Dragon Bowl",
        "City": "Delhi",
        "Cuisines": "Chinese",
        "Approx_Cost(for two people)": "500",
        "Rate": "3.9",
        "Votes": "91",
    },
    {
        "Restaurant Name": "",
        "City": "Mumbai",
        "Cuisines": "Indian",
    },
]


def test_load_restaurants_from_rows_normalizes_valid_records() -> None:
    restaurants = load_restaurants_from_rows(RAW_ROWS)

    assert len(restaurants) == 2
    assert restaurants[0].name == "Pasta House"
    assert restaurants[1].name == "Dragon Bowl"


def test_cache_round_trip(tmp_path: Path) -> None:
    restaurants = load_restaurants_from_rows(RAW_ROWS)
    cache_path = tmp_path / "restaurants.json"

    save_restaurants_to_cache(restaurants, cache_path)
    loaded = load_restaurants_from_cache(cache_path)

    assert loaded == restaurants


def test_repository_lists_locations_and_cuisines() -> None:
    restaurants = load_restaurants_from_rows(RAW_ROWS)
    repository = RestaurantRepository(restaurants)

    assert repository.count() == 2
    assert repository.locations() == ["Bangalore", "Delhi"]
    assert repository.cuisines() == ["Cafe", "Chinese", "Italian"]
    assert [restaurant.name for restaurant in repository.sample(1)] == ["Pasta House"]
