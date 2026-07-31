"""LLM client wrapper for restaurant recommendation ranking."""

from __future__ import annotations

from typing import Protocol

from zomato_recommender.config import Settings, get_settings


class LLMError(RuntimeError):
    """Raised when the LLM provider cannot return a usable response."""


class LLMClient(Protocol):
    """Protocol used by the recommendation engine and tests."""

    def complete_json(self, prompt: str) -> str:
        """Return the provider response as text."""


class OpenAILLMClient:
    """OpenAI-backed LLM client.

    The implementation uses Chat Completions with JSON mode for broad SDK
    compatibility.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not configured")

        try:
            from openai import OpenAI
        except ModuleNotFoundError as exc:
            raise LLMError("The 'openai' package is required for LLM recommendations") from exc

        self._client = OpenAI(
            api_key=self.settings.openai_api_key,
            timeout=self.settings.llm_timeout_seconds,
        )

    def complete_json(self, prompt: str) -> str:
        """Call the configured OpenAI model and return response text."""

        try:
            response = self._client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You return valid JSON for grounded restaurant recommendations.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                timeout=self.settings.llm_timeout_seconds,
            )
            content = response.choices[0].message.content
        except Exception as exc:
            raise LLMError("LLM request failed") from exc

        if not content:
            raise LLMError("LLM returned an empty response")

        return content
