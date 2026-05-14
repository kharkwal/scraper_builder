"""Anthropic Claude API client with retry logic and structured logging."""

from __future__ import annotations

import asyncio
from typing import Any

import anthropic
import structlog

from backend.llm.response_parser import extract_json

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)


class AnthropicClient:
    """Async client for the Anthropic Claude API.

    Provides automatic retries with exponential backoff, token-usage
    tracking, and a convenience method for JSON responses.
    """

    _MAX_RETRIES: int = 3
    _BASE_DELAY: float = 1.0

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514") -> None:
        self._client: anthropic.AsyncAnthropic = anthropic.AsyncAnthropic(api_key=api_key)
        self._model: str = model
        self._total_input_tokens: int = 0
        self._total_output_tokens: int = 0

    # -- public API -----------------------------------------------------------

    async def complete(
        self,
        system: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> str:
        """Send a chat-completion request with automatic retry.

        Returns the assistant's text content.
        """
        last_error: Exception | None = None

        for attempt in range(1, self._MAX_RETRIES + 1):
            try:
                response = await self._client.messages.create(
                    model=self._model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system,
                    messages=messages,
                )

                input_tokens: int = response.usage.input_tokens
                output_tokens: int = response.usage.output_tokens
                self._total_input_tokens += input_tokens
                self._total_output_tokens += output_tokens

                logger.info(
                    event="anthropic_completion",
                    model=self._model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_input_tokens=self._total_input_tokens,
                    total_output_tokens=self._total_output_tokens,
                    attempt=attempt,
                )

                text: str = response.content[0].text
                return text

            except anthropic.RateLimitError as exc:
                last_error = exc
                delay = self._BASE_DELAY * (2 ** (attempt - 1))
                logger.warning(
                    event="anthropic_rate_limit",
                    attempt=attempt,
                    delay_seconds=delay,
                    error=str(exc),
                )
                if attempt < self._MAX_RETRIES:
                    await asyncio.sleep(delay)

            except anthropic.APIConnectionError as exc:
                last_error = exc
                delay = self._BASE_DELAY * (2 ** (attempt - 1))
                logger.warning(
                    event="anthropic_connection_error",
                    attempt=attempt,
                    delay_seconds=delay,
                    error=str(exc),
                )
                if attempt < self._MAX_RETRIES:
                    await asyncio.sleep(delay)

            except anthropic.APIStatusError as exc:
                last_error = exc
                logger.error(
                    event="anthropic_api_error",
                    status_code=exc.status_code,
                    error=str(exc),
                )
                raise

        assert last_error is not None
        logger.error(event="anthropic_retries_exhausted", attempts=self._MAX_RETRIES)
        raise last_error

    async def complete_json(
        self,
        system: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 4096,
    ) -> dict[str, Any]:
        """Call :meth:`complete` and parse the response as JSON."""
        raw: str = await self.complete(
            system=system,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.0,
        )
        return extract_json(raw)

    # -- introspection --------------------------------------------------------

    @property
    def total_input_tokens(self) -> int:
        return self._total_input_tokens

    @property
    def total_output_tokens(self) -> int:
        return self._total_output_tokens