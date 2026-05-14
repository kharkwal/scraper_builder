"""Base agent class providing LLM interaction and response parsing."""

from __future__ import annotations

import asyncio
from typing import Any

import structlog

from backend.llm.client import AnthropicClient
from backend.llm.response_parser import extract_code, extract_json


class BaseAgent:
    """Base class for all AI agents.

    Provides shared LLM calling logic with retry, logging, and
    response-parsing helpers.
    """

    MAX_RETRIES: int = 3
    RETRY_BACKOFF: float = 1.0

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        self.llm = llm_client
        self.log: structlog.BoundLogger = logger or structlog.get_logger(
            agent=self.__class__.__name__,
        )

    # -------------------------------------------------------------------------
    # LLM helpers
    # -------------------------------------------------------------------------

    async def call_llm(
        self,
        system_prompt: str,
        user_message: str,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> str:
        """Call Claude with exponential-backoff retry and structured logging.

        Returns the raw text response from the model.
        """
        last_exc: Exception | None = None
        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                self.log.debug(
                    "llm_call_start",
                    attempt=attempt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )

                response: str = await self.llm.complete(
                    system_prompt=system_prompt,
                    user_message=user_message,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )

                self.log.debug("llm_call_success", response_length=len(response))
                return response

            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                wait = self.RETRY_BACKOFF * (2 ** (attempt - 1))
                self.log.warning(
                    "llm_call_failed",
                    attempt=attempt,
                    error=str(exc),
                    retry_in=wait,
                )

                if attempt < self.MAX_RETRIES:
                    await asyncio.sleep(wait)

        raise RuntimeError(
            f"LLM call failed after {self.MAX_RETRIES} attempts"
        ) from last_exc

    # -------------------------------------------------------------------------
    # Response parsing
    # -------------------------------------------------------------------------

    def parse_json_response(self, response: str) -> dict[str, Any]:
        """Extract a JSON object from an LLM response string."""
        return extract_json(response)

    def parse_code_response(self, response: str) -> str:
        """Extract a Python code block from an LLM response string."""
        return extract_code(response)