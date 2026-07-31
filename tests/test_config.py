import pytest

from zomato_recommender.config import Settings


def test_settings_reject_blank_dataset_name() -> None:
    with pytest.raises(ValueError):
        Settings(dataset_name=" ")


def test_settings_reject_blank_model_name() -> None:
    with pytest.raises(ValueError):
        Settings(openai_model=" ")


def test_settings_uses_gemini_active_provider_values() -> None:
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="test-key",
        gemini_model="gemini-test-model",
    )

    assert settings.llm_enabled
    assert settings.active_api_key == "test-key"
    assert settings.active_model == "gemini-test-model"
    assert settings.active_base_url == "https://generativelanguage.googleapis.com/v1beta/openai/"


def test_settings_uses_groq_active_provider_values() -> None:
    settings = Settings(
        llm_provider="groq",
        groq_api_key="test-key",
        groq_model="groq-test-model",
    )

    assert settings.llm_enabled
    assert settings.active_api_key == "test-key"
    assert settings.active_model == "groq-test-model"
    assert settings.active_base_url == "https://api.groq.com/openai/v1"
