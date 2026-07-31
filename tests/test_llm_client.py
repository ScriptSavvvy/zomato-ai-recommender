from unittest.mock import patch

import pytest

from zomato_recommender.config import Settings
from zomato_recommender.recommendation.llm_client import LLMError, OpenAILLMClient


def test_llm_client_rejects_missing_active_key() -> None:
    with pytest.raises(LLMError):
        OpenAILLMClient(Settings(llm_provider="gemini"))


def test_llm_client_uses_gemini_openai_compatible_base_url() -> None:
    with patch("openai.OpenAI") as openai_class:
        OpenAILLMClient(
            Settings(
                llm_provider="gemini",
                gemini_api_key="test-key",
                gemini_model="gemini-test-model",
            )
        )

    openai_class.assert_called_once_with(
        api_key="test-key",
        timeout=30,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    )


def test_llm_client_uses_groq_openai_compatible_base_url() -> None:
    with patch("openai.OpenAI") as openai_class:
        OpenAILLMClient(
            Settings(
                llm_provider="groq",
                groq_api_key="test-key",
                groq_model="groq-test-model",
            )
        )

    openai_class.assert_called_once_with(
        api_key="test-key",
        timeout=30,
        base_url="https://api.groq.com/openai/v1",
    )
