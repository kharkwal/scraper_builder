"""Agent for discovering extractable data fields from recorded browser content."""

from __future__ import annotations

from typing import Any

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import FIELD_DISCOVERY_PROMPT
from backend.llm.response_parser import extract_json_array


class FieldDiscoveryAgent(BaseAgent):
    """Analyze HTML and JSON responses to identify extractable data fields."""

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        super().__init__(llm_client, logger)

    async def discover_fields(
        self,
        html_responses: list[str],
        json_responses: list[dict[str, Any]],
        actions_summary: str,
    ) -> list[dict[str, Any]]:
        """Identify extractable fields from captured content.

        Parameters
        ----------
        html_responses:
            Raw HTML bodies captured during recording.
        json_responses:
            Parsed JSON API response bodies captured during recording.
        actions_summary:
            Human-readable summary of browser actions performed.

        Returns
        -------
        list[dict]
            Each dict contains:
            - name (str): normalised field name
            - type (str): inferred data type (text, number, url, date, etc.)
            - sample_value (str): example value found in the content
            - source_type (str): "html" or "json"
        """
        self.log.info(
            "field_discovery_start",
            html_count=len(html_responses),
            json_count=len(json_responses),
        )

        content_sections = self._build_content_sections(
            html_responses, json_responses
        )

        user_message = (
            f"## User Actions Summary\n{actions_summary}\n\n"
            f"## Captured Content\n{content_sections}"
        )

        response = await self.call_llm(
            system_prompt=FIELD_DISCOVERY_PROMPT,
            user_message=user_message,
            max_tokens=4096,
            temperature=0.0,
        )

        raw_fields: list[dict[str, Any]] = extract_json_array(response)
        validated = self._validate_fields(
            raw_fields, html_responses, json_responses
        )

        self.log.info(
            "field_discovery_complete",
            raw_count=len(raw_fields),
            validated_count=len(validated),
        )

        return validated

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    @staticmethod
    def _build_content_sections(
        html_responses: list[str],
        json_responses: list[dict[str, Any]],
    ) -> str:
        """Combine HTML and JSON content into a single prompt section."""
        import json

        parts: list[str] = []
        
        for idx, html in enumerate(html_responses):
            truncated = html[:8000]
            parts.append(
                f"### HTML Response {idx + 1}\n```html\n{truncated}\n```"
            )

        for idx, data in enumerate(json_responses):
            serialised = json.dumps(data, indent=2, default=str)[:8000]
            parts.append(
                f"### JSON Response {idx + 1}\n```json\n{serialised}\n```"
            )

        return "\n\n".join(parts)

    @staticmethod
    def _validate_fields(
        fields: list[dict[str, Any]],
        html_responses: list[str],
        json_responses: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Keep only fields whose sample value exists in the source content."""
        import json

        combined_html = "\n".join(html_responses)
        combined_json = json.dumps(json_responses, default=str)

        validated: list[dict[str, Any]] = []
        for field in fields:
            sample = str(field.get("sample_value", ""))
            if not sample:
                continue

            source_type = field.get("source_type", "html")
            if source_type == "json" and sample in combined_json:
                validated.append(field)
            elif source_type == "html" and sample in combined_html:
                validated.append(field)
            elif sample in combined_html or sample in combined_json:
                validated.append(field)

        return validated