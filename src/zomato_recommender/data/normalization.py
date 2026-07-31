"""Normalization helpers for raw restaurant dataset rows."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Mapping
from typing import Any

from zomato_recommender.models import Restaurant


MISSING_VALUES = {"", "-", "--", "na", "n/a", "none", "null", "nan", "new", "not rated"}

FIELD_ALIASES = {
    "name": (
        "name",
        "restaurant_name",
        "restaurant name",
        "restaurant",
        "rest_name",
        "res_name",
    ),
    "location": (
        "location",
        "city",
        "locality",
        "area",
        "address",
        "listed_in(city)",
    ),
    "cuisines": (
        "cuisines",
        "cuisine",
        "food_type",
        "food type",
        "listed_in(type)",
    ),
    "average_cost": (
        "average_cost",
        "average cost",
        "average_cost_for_two",
        "average cost for two",
        "approx_cost(for two people)",
        "cost",
        "cost_for_two",
        "price",
    ),
    "rating": (
        "rating",
        "rate",
        "aggregate_rating",
        "aggregate rating",
        "rating_text",
    ),
    "votes": (
        "votes",
        "vote",
        "review_count",
        "reviews",
        "num_reviews",
    ),
    "restaurant_type": (
        "restaurant_type",
        "restaurant type",
        "type",
        "rest_type",
        "listed_in(type)",
    ),
    "tags": (
        "tags",
        "highlights",
        "features",
        "known_for",
        "metadata",
    ),
}


def normalize_text(value: Any) -> str:
    """Return a trimmed display string for a raw value."""

    if value is None:
        return ""

    if isinstance(value, float) and math.isnan(value):
        return ""

    text = str(value).strip()
    return "" if text.lower() in MISSING_VALUES else text


def normalize_key(value: str) -> str:
    """Normalize a field name for alias matching."""

    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def normalized_lookup(row: Mapping[str, Any], aliases: tuple[str, ...]) -> Any:
    """Find a raw row value by trying known aliases."""

    normalized_row = {normalize_key(key): value for key, value in row.items()}
    for alias in aliases:
        key = normalize_key(alias)
        if key in normalized_row:
            return normalized_row[key]
    return None


def parse_rating(value: Any) -> float | None:
    """Parse a restaurant rating into a 0-5 float."""

    text = normalize_text(value)
    if not text:
        return None

    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return None

    rating = float(match.group(0))
    if rating < 0 or rating > 5:
        return None

    return rating


def parse_cost(value: Any) -> float | None:
    """Parse an average cost value into a float."""

    text = normalize_text(value)
    if not text:
        return None

    numbers = re.findall(r"\d+(?:,\d{2,3})*(?:\.\d+)?|\d+(?:\.\d+)?", text)
    if not numbers:
        return None

    parsed = [float(number.replace(",", "")) for number in numbers]
    if not parsed:
        return None

    if len(parsed) >= 2 and re.search(r"\d\s*(?:-|to)\s*\d", text, flags=re.IGNORECASE):
        return sum(parsed[:2]) / 2

    return parsed[0]


def parse_int(value: Any) -> int | None:
    """Parse an integer-like dataset value."""

    text = normalize_text(value)
    if not text:
        return None

    match = re.search(r"\d+(?:,\d{2,3})*", text)
    if not match:
        return None

    return int(match.group(0).replace(",", ""))


def parse_cuisines(value: Any) -> list[str]:
    """Parse cuisine values into a clean list."""

    if value is None:
        return []

    if isinstance(value, (list, tuple, set)):
        raw_parts = [str(item) for item in value]
    else:
        text = normalize_text(value)
        if not text:
            return []
        raw_parts = re.split(r",|/|\||;", text)

    cuisines: list[str] = []
    seen: set[str] = set()
    for part in raw_parts:
        cuisine = normalize_text(part)
        if not cuisine:
            continue
        key = cuisine.casefold()
        if key not in seen:
            cuisines.append(cuisine)
            seen.add(key)

    return cuisines


def parse_tags(value: Any) -> list[str]:
    """Parse optional tag-like metadata into a clean list."""

    return parse_cuisines(value)


def build_restaurant_id(name: str, location: str, cuisines: list[str]) -> str:
    """Build a stable ID from normalized identifying fields."""

    source = "|".join([name.casefold(), location.casefold(), ",".join(c.casefold() for c in cuisines)])
    digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]
    return f"restaurant_{digest}"


def normalize_restaurant_row(row: Mapping[str, Any]) -> Restaurant | None:
    """Normalize one raw dataset row into a Restaurant model.

    Rows without a usable name are excluded. Rows without location are excluded for
    the initial city/locality-based recommendation flow.
    """

    name = normalize_text(normalized_lookup(row, FIELD_ALIASES["name"]))
    location = normalize_text(normalized_lookup(row, FIELD_ALIASES["location"]))

    if not name or not location:
        return None

    cuisines = parse_cuisines(normalized_lookup(row, FIELD_ALIASES["cuisines"]))
    average_cost = parse_cost(normalized_lookup(row, FIELD_ALIASES["average_cost"]))
    rating = parse_rating(normalized_lookup(row, FIELD_ALIASES["rating"]))
    votes = parse_int(normalized_lookup(row, FIELD_ALIASES["votes"]))
    restaurant_type = normalize_text(normalized_lookup(row, FIELD_ALIASES["restaurant_type"])) or None
    tags = parse_tags(normalized_lookup(row, FIELD_ALIASES["tags"]))

    return Restaurant(
        id=build_restaurant_id(name, location, cuisines),
        name=name,
        location=location,
        cuisines=cuisines,
        average_cost=average_cost,
        rating=rating,
        votes=votes,
        restaurant_type=restaurant_type,
        tags=tags,
        raw=dict(row),
    )


def deduplicate_restaurants(restaurants: list[Restaurant]) -> list[Restaurant]:
    """Deduplicate restaurants and keep the most complete record."""

    by_key: dict[tuple[str, str, tuple[str, ...]], Restaurant] = {}

    for restaurant in restaurants:
        key = (
            restaurant.name.casefold(),
            restaurant.location.casefold(),
            tuple(cuisine.casefold() for cuisine in restaurant.cuisines),
        )
        current = by_key.get(key)
        if current is None or completeness_score(restaurant) > completeness_score(current):
            by_key[key] = restaurant

    return list(by_key.values())


def completeness_score(restaurant: Restaurant) -> int:
    """Score how complete a normalized restaurant record is."""

    return sum(
        [
            bool(restaurant.name),
            bool(restaurant.location),
            bool(restaurant.cuisines),
            restaurant.average_cost is not None,
            restaurant.rating is not None,
            restaurant.votes is not None,
            restaurant.restaurant_type is not None,
            bool(restaurant.tags),
        ]
    )


def normalize_restaurant_rows(rows: list[Mapping[str, Any]]) -> list[Restaurant]:
    """Normalize and deduplicate raw dataset rows."""

    restaurants = [restaurant for row in rows if (restaurant := normalize_restaurant_row(row)) is not None]
    return deduplicate_restaurants(restaurants)
