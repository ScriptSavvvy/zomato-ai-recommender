"""Shared data models for the recommendation system."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


BudgetLabel = Literal["low", "medium", "high"]


class Restaurant(BaseModel):
    """Normalized restaurant record used throughout the application."""

    id: str
    name: str
    location: str
    cuisines: list[str]
    average_cost: float | None = None
    rating: float | None = None
    votes: int | None = None
    restaurant_type: str | None = None
    tags: list[str] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class UserPreferences(BaseModel):
    """Validated user preference input."""

    location: str
    budget: BudgetLabel | None = None
    max_cost: float | None = None
    cuisines: list[str] = Field(default_factory=list)
    minimum_rating: float = 0
    additional_preferences: str | None = None
    result_count: int = 5

    @field_validator("location")
    @classmethod
    def location_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("location is required")
        return value

    @field_validator("minimum_rating")
    @classmethod
    def rating_must_be_valid(cls, value: float) -> float:
        if value < 0 or value > 5:
            raise ValueError("minimum_rating must be between 0 and 5")
        return value

    @field_validator("result_count")
    @classmethod
    def result_count_must_be_valid(cls, value: int) -> int:
        if value < 1 or value > 20:
            raise ValueError("result_count must be between 1 and 20")
        return value

    @field_validator("max_cost")
    @classmethod
    def max_cost_must_be_positive(cls, value: float | None) -> float | None:
        if value is not None and value <= 0:
            raise ValueError("max_cost must be greater than zero")
        return value

    @field_validator("cuisines")
    @classmethod
    def normalize_cuisines(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value.strip()]

    @field_validator("additional_preferences")
    @classmethod
    def additional_preferences_must_be_reasonable(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if len(value) > 500:
            raise ValueError("additional_preferences must be 500 characters or fewer")
        return value


class Recommendation(BaseModel):
    """Final restaurant recommendation returned to users."""

    restaurant_id: str
    rank: int
    name: str
    cuisine: str
    rating: float | None = None
    estimated_cost: float | None = None
    location: str
    explanation: str


class RecommendationResponse(BaseModel):
    """Top-level recommendation response."""

    recommendations: list[Recommendation]
    summary: str | None = None
    filters_relaxed: bool = False
    fallback_used: bool = False
