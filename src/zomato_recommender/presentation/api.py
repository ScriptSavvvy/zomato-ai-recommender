"""FastAPI service for restaurant recommendations."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from zomato_recommender.config import Settings, get_settings
from zomato_recommender.data.ingestion import DatasetLoadError, load_restaurants
from zomato_recommender.data.repository import RestaurantRepository
from zomato_recommender.models import RecommendationResponse, Restaurant, UserPreferences
from zomato_recommender.observability import configure_logging
from zomato_recommender.recommendation.engine import recommend_restaurants


logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"


class ApiState:
    """Lazy application state for the API service."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._restaurants: list[Restaurant] | None = None

    def restaurants(self) -> list[Restaurant]:
        """Load and cache normalized restaurant records."""

        if self._restaurants is None:
            logger.info("api_restaurant_load_started")
            self._restaurants = load_restaurants(settings=self.settings, use_cache=True)
            logger.info("api_restaurant_load_completed restaurant_count=%s", len(self._restaurants))
        return self._restaurants

    def repository(self) -> RestaurantRepository:
        """Return a repository over cached restaurants."""

        return RestaurantRepository(self.restaurants())


def create_app(state: ApiState | None = None) -> FastAPI:
    """Create the FastAPI application."""

    state = state or ApiState()
    configure_logging(state.settings.log_level)

    app = FastAPI(
        title="Zomato AI Restaurant Recommender",
        version="0.1.0",
        description="Restaurant recommendations using structured filtering and optional LLM ranking.",
    )
    app.state.recommender_state = state
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def web_app() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "llm_provider": state.settings.llm_provider,
            "llm_enabled": state.settings.llm_enabled,
        }

    @app.post("/recommendations", response_model=RecommendationResponse)
    def recommendations(preferences: UserPreferences) -> RecommendationResponse:
        try:
            restaurants = state.restaurants()
        except DatasetLoadError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        return recommend_restaurants(restaurants, preferences, settings=state.settings)

    @app.get("/metadata/locations")
    def locations() -> dict[str, list[str]]:
        try:
            repository = state.repository()
        except DatasetLoadError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {"locations": repository.locations()}

    @app.get("/metadata/cuisines")
    def cuisines() -> dict[str, list[str]]:
        try:
            repository = state.repository()
        except DatasetLoadError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {"cuisines": repository.cuisines()}

    return app


app = create_app()
