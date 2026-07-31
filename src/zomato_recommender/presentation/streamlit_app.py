"""Streamlit interface for the Zomato recommender."""

from __future__ import annotations

from collections.abc import Iterable

from pydantic import ValidationError

from zomato_recommender.config import Settings, get_settings
from zomato_recommender.data.ingestion import DatasetLoadError, load_restaurants
from zomato_recommender.data.repository import RestaurantRepository
from zomato_recommender.models import Recommendation, Restaurant, UserPreferences
from zomato_recommender.recommendation.engine import recommend_restaurants


def run() -> None:
    """Run the Streamlit app."""

    try:
        import streamlit as st
    except ModuleNotFoundError as exc:
        raise RuntimeError("Install Streamlit with 'pip install streamlit' to run this UI.") from exc

    settings = get_settings()

    st.set_page_config(
        page_title="Zomato AI Recommender",
        layout="wide",
    )

    st.title("Zomato AI Restaurant Recommender")

    try:
        restaurants = cached_restaurants()
    except DatasetLoadError as exc:
        st.error(f"Could not load restaurant data: {exc}")
        return

    repository = RestaurantRepository(restaurants)

    with st.sidebar:
        st.header("Preferences")
        preferences = preference_form(repository, settings)

    if preferences is None:
        st.info("Enter a location to start.")
        return

    response = recommend_restaurants(restaurants, preferences, settings=settings)

    if response.filters_relaxed:
        st.warning("No exact matches were found, so some filters were relaxed.")
    if response.fallback_used:
        st.info("AI ranking is unavailable; using deterministic ranking.")
    if response.summary:
        st.write(response.summary)

    if not response.recommendations:
        st.error("No restaurants matched these preferences. Try a different location, cuisine, budget, or rating.")
        return

    for recommendation in response.recommendations:
        render_recommendation(recommendation)


def cached_restaurants() -> list[Restaurant]:
    """Load restaurants through Streamlit cache when available."""

    import streamlit as st

    @st.cache_resource(show_spinner="Loading restaurant data...")
    def _load() -> list[Restaurant]:
        return load_restaurants(use_cache=True)

    return _load()


def preference_form(repository: RestaurantRepository, settings: Settings) -> UserPreferences | None:
    """Render controls and return validated user preferences."""

    import streamlit as st

    known_locations = repository.locations()
    known_cuisines = repository.cuisines()

    location = st.text_input("Location", value="Bangalore", placeholder="City or locality")
    budget = st.selectbox("Budget", ["Any", "low", "medium", "high"], index=0)
    selected_cuisines = st.multiselect("Cuisine", known_cuisines, default=default_cuisines(known_cuisines))
    minimum_rating = st.slider("Minimum rating", min_value=0.0, max_value=5.0, value=4.0, step=0.1)
    result_count = st.slider(
        "Results",
        min_value=1,
        max_value=10,
        value=min(settings.default_result_count, 10),
        step=1,
    )
    additional_preferences = st.text_area(
        "Additional preferences",
        placeholder="family friendly, quick service, date night, vegetarian",
        max_chars=500,
    )

    if known_locations:
        with st.expander("Known locations", expanded=False):
            st.caption(", ".join(known_locations[:80]))

    if not location.strip():
        return None

    try:
        return UserPreferences(
            location=location,
            budget=None if budget == "Any" else budget,
            cuisines=list(selected_cuisines),
            minimum_rating=minimum_rating,
            additional_preferences=additional_preferences or None,
            result_count=result_count,
        )
    except ValidationError as exc:
        st.error(str(exc))
        return None


def default_cuisines(cuisines: Iterable[str]) -> list[str]:
    """Pick useful defaults if present in the dataset."""

    cuisine_set = set(cuisines)
    return ["Italian"] if "Italian" in cuisine_set else []


def render_recommendation(recommendation: Recommendation) -> None:
    """Render one recommendation in Streamlit."""

    import streamlit as st

    with st.container(border=True):
        st.subheader(f"{recommendation.rank}. {recommendation.name}")
        columns = st.columns(4)
        columns[0].metric("Rating", "Unavailable" if recommendation.rating is None else f"{recommendation.rating:.1f}")
        columns[1].metric(
            "Cost for two",
            "Unavailable" if recommendation.estimated_cost is None else f"{recommendation.estimated_cost:.0f}",
        )
        columns[2].write("Location")
        columns[2].markdown(f"**{recommendation.location}**")
        columns[3].write("Cuisine")
        columns[3].markdown(f"**{recommendation.cuisine or 'Unavailable'}**")
        st.write(recommendation.explanation)


if __name__ == "__main__":
    run()
