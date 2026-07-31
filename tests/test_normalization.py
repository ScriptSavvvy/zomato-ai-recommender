from zomato_recommender.data.normalization import (
    deduplicate_restaurants,
    normalize_restaurant_row,
    normalize_restaurant_rows,
    parse_cost,
    parse_cuisines,
    parse_int,
    parse_rating,
)


def test_parse_rating_accepts_common_formats() -> None:
    assert parse_rating("4.1") == 4.1
    assert parse_rating("4.1/5") == 4.1
    assert parse_rating("Rated 3.8") == 3.8


def test_parse_rating_rejects_missing_or_invalid_values() -> None:
    assert parse_rating(None) is None
    assert parse_rating("NEW") is None
    assert parse_rating("-") is None
    assert parse_rating("6.5") is None


def test_parse_cost_accepts_currency_commas_and_ranges() -> None:
    assert parse_cost("1200") == 1200
    assert parse_cost("₹1,200") == 1200
    assert parse_cost("800-1200") == 1000
    assert parse_cost("800 to 1200") == 1000


def test_parse_cost_handles_missing_or_text_values() -> None:
    assert parse_cost(None) is None
    assert parse_cost("Not available") is None
    assert parse_cost("-") is None


def test_parse_int_accepts_commas() -> None:
    assert parse_int("1,234") == 1234
    assert parse_int("Votes: 99") == 99
    assert parse_int("No votes") is None


def test_parse_cuisines_splits_and_deduplicates_values() -> None:
    assert parse_cuisines("Italian, Chinese / North Indian | Cafe") == [
        "Italian",
        "Chinese",
        "North Indian",
        "Cafe",
    ]
    assert parse_cuisines(["Italian", " italian ", "", None]) == ["Italian"]


def test_normalize_restaurant_row_maps_common_aliases() -> None:
    restaurant = normalize_restaurant_row(
        {
            "Restaurant Name": "  Pasta House  ",
            "City": " Bangalore ",
            "Cuisines": "Italian, Cafe",
            "Approx_Cost(for two people)": "₹1,200",
            "Rate": "4.2/5",
            "Votes": "1,234",
            "Rest_Type": "Casual Dining",
            "Highlights": "Family Friendly, Quick Service",
        }
    )

    assert restaurant is not None
    assert restaurant.name == "Pasta House"
    assert restaurant.location == "Bangalore"
    assert restaurant.cuisines == ["Italian", "Cafe"]
    assert restaurant.average_cost == 1200
    assert restaurant.rating == 4.2
    assert restaurant.votes == 1234
    assert restaurant.restaurant_type == "Casual Dining"
    assert restaurant.tags == ["Family Friendly", "Quick Service"]


def test_normalize_restaurant_row_excludes_rows_without_name_or_location() -> None:
    assert normalize_restaurant_row({"City": "Bangalore"}) is None
    assert normalize_restaurant_row({"Restaurant Name": "Cafe"}) is None


def test_normalize_restaurant_rows_deduplicates_records() -> None:
    restaurants = normalize_restaurant_rows(
        [
            {
                "Restaurant Name": "Cafe One",
                "City": "Delhi",
                "Cuisines": "Cafe",
                "Rate": "4.0",
            },
            {
                "Restaurant Name": "Cafe One",
                "City": "Delhi",
                "Cuisines": "Cafe",
                "Rate": "4.1",
                "Votes": "20",
            },
        ]
    )

    assert len(restaurants) == 1
    assert restaurants[0].rating == 4.1
    assert restaurants[0].votes == 20


def test_deduplicate_restaurants_keeps_most_complete_record() -> None:
    first = normalize_restaurant_row(
        {
            "Restaurant Name": "Cafe One",
            "City": "Delhi",
            "Cuisines": "Cafe",
        }
    )
    second = normalize_restaurant_row(
        {
            "Restaurant Name": "Cafe One",
            "City": "Delhi",
            "Cuisines": "Cafe",
            "Rate": "4.1",
            "Votes": "20",
        }
    )

    assert first is not None
    assert second is not None
    assert deduplicate_restaurants([first, second]) == [second]
