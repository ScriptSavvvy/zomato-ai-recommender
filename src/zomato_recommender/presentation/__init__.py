"""User-facing presentation layers such as CLI, Streamlit, or API."""

from zomato_recommender.presentation.cli import format_recommendation_response, main

__all__ = ["format_recommendation_response", "main"]
