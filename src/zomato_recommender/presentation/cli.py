"""Command-line interface for restaurant recommendations."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from pydantic import ValidationError

from zomato_recommender.config import Settings, get_settings
from zomato_recommender.data.ingestion import DatasetLoadError, load_restaurants
from zomato_recommender.models import BudgetLabel, RecommendationResponse, UserPreferences
from zomato_recommender.observability import configure_logging
from zomato_recommender.recommendation.engine import recommend_restaurants


logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""

    parser = argparse.ArgumentParser(
        prog="zomato-recommender",
        description="Recommend restaurants from the Zomato dataset.",
    )
    parser.add_argument("--location", help="City or locality, such as Bangalore or Indiranagar.")
    parser.add_argument("--budget", choices=["low", "medium", "high"], help="Budget label.")
    parser.add_argument("--max-cost", type=float, help="Explicit maximum average cost.")
    parser.add_argument(
        "--cuisine",
        action="append",
        default=[],
        help="Cuisine preference. Can be repeated or comma-separated.",
    )
    parser.add_argument("--minimum-rating", type=float, default=0, help="Minimum rating from 0 to 5.")
    parser.add_argument("--preferences", help="Additional free-text preferences.")
    parser.add_argument("--results", type=int, default=None, help="Number of recommendations to show.")
    parser.add_argument(
        "--no-interactive",
        action="store_true",
        help="Return validation errors instead of prompting for missing required values.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the restaurant recommendation CLI."""

    parser = build_parser()
    parsed_argv = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(parsed_argv)
    args.interactive = not args.no_interactive and len(parsed_argv) == 0
    settings = get_settings()
    configure_logging("DEBUG" if args.verbose else settings.log_level)

    try:
        preferences = preferences_from_args(args, settings)
    except (ValidationError, ValueError) as exc:
        logger.warning("cli_invalid_preferences")
        print("Invalid preferences:")
        print(exc)
        return 2

    try:
        logger.info("cli_data_load_started")
        print("Loading restaurant data...")
        restaurants = load_restaurants(settings=settings, use_cache=True)
    except DatasetLoadError as exc:
        logger.error("cli_data_load_failed")
        print(f"Could not load restaurant data: {exc}")
        return 1

    logger.info("cli_recommendation_started restaurant_count=%s", len(restaurants))
    response = recommend_restaurants(restaurants, preferences, settings=settings)
    print(format_recommendation_response(response))
    logger.info("cli_recommendation_completed recommendation_count=%s", len(response.recommendations))
    return 0


def preferences_from_args(args: argparse.Namespace, settings: Settings) -> UserPreferences:
    """Create validated preferences from parsed CLI args."""

    location = args.location
    if not location and is_interactive(args):
        location = prompt_required("Location")

    budget = args.budget
    if budget is None and is_interactive(args):
        budget = prompt_optional("Budget (low/medium/high)")
        if budget == "":
            budget = None

    cuisines = parse_cuisines(args.cuisine)
    if not cuisines and is_interactive(args):
        cuisines = parse_cuisines([prompt_optional("Cuisine")])

    minimum_rating = args.minimum_rating
    if args.minimum_rating == 0 and is_interactive(args):
        raw_rating = prompt_optional("Minimum rating (0-5)")
        if raw_rating:
            minimum_rating = float(raw_rating)

    additional_preferences = args.preferences
    if not additional_preferences and is_interactive(args):
        additional_preferences = prompt_optional("Additional preferences")

    result_count = args.results or settings.default_result_count

    return UserPreferences(
        location=location or "",
        budget=budget_as_label(budget),
        max_cost=args.max_cost,
        cuisines=cuisines,
        minimum_rating=minimum_rating,
        additional_preferences=additional_preferences,
        result_count=result_count,
    )


def is_interactive(args: argparse.Namespace) -> bool:
    """Return whether missing values should be prompted for."""

    return bool(getattr(args, "interactive", False))


def parse_cuisines(values: Sequence[str | None]) -> list[str]:
    """Parse repeated or comma-separated cuisine arguments."""

    cuisines: list[str] = []
    seen: set[str] = set()

    for value in values:
        if not value:
            continue
        for cuisine in value.split(","):
            normalized = cuisine.strip()
            key = normalized.casefold()
            if normalized and key not in seen:
                cuisines.append(normalized)
                seen.add(key)

    return cuisines


def budget_as_label(value: str | None) -> BudgetLabel | None:
    """Validate an optional budget string as a known label."""

    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"low", "medium", "high"}:
        return normalized  # type: ignore[return-value]
    raise ValueError("budget must be one of: low, medium, high")


def prompt_required(label: str) -> str:
    """Prompt until a required value is provided."""

    while True:
        value = input(f"{label}: ").strip()
        if value:
            return value
        print(f"{label} is required.")


def prompt_optional(label: str) -> str:
    """Prompt for an optional value."""

    return input(f"{label}: ").strip()


def format_recommendation_response(response: RecommendationResponse) -> str:
    """Format recommendations for terminal output."""

    lines: list[str] = ["", "Recommendations", "---------------"]

    if response.filters_relaxed:
        lines.append("Note: No exact matches were found, so some filters were relaxed.")

    if response.fallback_used:
        lines.append("Note: AI ranking is unavailable; using deterministic ranking.")

    if response.summary:
        lines.extend(["", response.summary])

    if not response.recommendations:
        return "\n".join(lines)

    for recommendation in response.recommendations:
        rating = "Rating unavailable" if recommendation.rating is None else f"Rating: {recommendation.rating:.1f}"
        cost = (
            "Cost unavailable"
            if recommendation.estimated_cost is None
            else f"Cost for two: {recommendation.estimated_cost:.0f}"
        )
        lines.extend(
            [
                "",
                f"{recommendation.rank}. {recommendation.name}",
                f"   Location: {recommendation.location}",
                f"   Cuisine: {recommendation.cuisine or 'Cuisine unavailable'}",
                f"   {rating} | {cost}",
                f"   Why: {recommendation.explanation}",
            ]
        )

    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
