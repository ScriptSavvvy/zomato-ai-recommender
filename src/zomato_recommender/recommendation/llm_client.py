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
    """OpenAI-compatible LLM client.

    Supports OpenAI, Groq, and Gemini through OpenAI-compatible chat
    completions.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.active_api_key:
            raise LLMError(f"{self.settings.llm_provider} API key is not configured")

        try:
            from openai import OpenAI
        except ModuleNotFoundError as exc:
            raise LLMError("The 'openai' package is required for LLM recommendations") from exc

        client_kwargs = {
            "api_key": self.settings.active_api_key,
            "timeout": self.settings.llm_timeout_seconds,
        }
        if self.settings.active_base_url:
            client_kwargs["base_url"] = self.settings.active_base_url

        self._client = OpenAI(**client_kwargs)

    def complete_json(self, prompt: str) -> str:
        """Call the configured provider and return response text."""

        try:
            request_kwargs = {
                "model": self.settings.active_model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You return valid JSON for grounded restaurant recommendations.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "timeout": self.settings.llm_timeout_seconds,
            }
            if self.settings.llm_provider != "gemini":
                request_kwargs["response_format"] = {"type": "json_object"}

            response = self._client.chat.completions.create(
                **request_kwargs,
            )
            content = response.choices[0].message.content
        except Exception as exc:
            raise LLMError(f"LLM request failed: {exc}") from exc

        if not content:
            raise LLMError("LLM returned an empty response")

        return content
