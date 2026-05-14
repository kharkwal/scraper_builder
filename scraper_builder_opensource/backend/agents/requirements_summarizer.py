"""Agent for producing a human-readable summary of scraper requirements."""

from __future__ import annotations

import json
from typing import Any

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import REQUIREMENTS_SUMMARY_PROMPT


class RequirementsSummarizerAgent(BaseAgent):
    """Summarise what the generated scraper will do in plain language."""

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        super().__init__(llm_client, logger)

    async def summarize(
        self,
        actions: dict[str, Any],
        network_logs: dict[str, Any],
        parser_config: dict[str, Any],
    ) -> str:
        """Create a Markdown-formatted summary of the scraping plan.

        Parameters
        ----------
        actions:
            Recorded browser actions (clicks, typing, navigation, etc.).
        network_logs:
            Captured network request/response data.
        parser_config:
            The field/selector configuration built by earlier agents.

        Returns
        -------
        str
            Markdown summary describing what the scraper does.
        """

        self.log.info("requirements_summary_start")

        user_message = (
            "## Browser Actions\n"
            f"```json\n{json.dumps(actions, indent=2, default=str)[:6000]}\n```\n\n"
            "## Network Activity\n"
            f"```json\n{json.dumps(network_logs, indent=2, default=str)[:6000]}\n```\n\n"
            "## Parser Configuration\n"
            f"```json\n{json.dumps(parser_config, indent=2, default=str)[:4000]}\n```\n\n"
            "Provide a clear, non-technical summary in Markdown that describes:\n"
            "1. What website/API is being scraped\n"
            "2. What data fields will be extracted\n"
            "3. How navigation/pagination works\n"
            "4. Any authentication or special requirements\n"
            "5. Expected output format"
        )

        response = await self.call_llm(
            system_prompt=REQUIREMENTS_SUMMARY_PROMPT,
            user_message=user_message,
            max_tokens=2048,
            temperature=0.2,
        )

        summary = response.strip()
        self.log.info("requirements_summary_complete", length=len(summary))

        return summary