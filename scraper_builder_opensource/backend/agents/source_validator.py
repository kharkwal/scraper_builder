"""Agent for validating data sources and generating/testing selectors."""
from __future__ import annotations

import asyncio
import json
from typing import Any

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import SOURCE_VALIDATION_PROMPT
from backend.utils.selector_executor import (
    execute_css,
    execute_jsonpath,
    execute_xpath,
    test_selector,
)


class SourceValidatorAgent(BaseAgent):
    """Generate and test selectors for each discovered field."""

    CONCURRENCY_LIMIT: int = 5

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        super().__init__(llm_client, logger)

    async def validate_sources(
        self,
        fields: list[dict[str, Any]],
        html_responses: list[str],
        json_responses: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Validate every field by generating and testing selectors.

        Returns the fields list enriched with `selector`,
        `fallback_selectors`, and `confidence` keys.
        """
        self.log.info("source_validation_start", field_count=len(fields))

        combined_html = "\n".join(html_responses) if html_responses else ""
        combined_json: dict[str, Any] = (
            json_responses[0] if len(json_responses) == 1 else {"responses": json_responses}
        ) if json_responses else {}

        semaphore = asyncio.Semaphore(self.CONCURRENCY_LIMIT)

        async def _bounded(field: dict[str, Any]) -> dict[str, Any]:
            async with semaphore:
                return await self._validate_single_field(
                    field, combined_html, combined_json
                )

        results = await asyncio.gather(
            *[_bounded(f) for f in fields],
            return_exceptions=True,
        )

        validated: list[dict[str, Any]] = []
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                self.log.error(
                    "field_validation_error",
                    field=fields[idx].get("name"),
                    error=str(result),
                )
                fields[idx]["confidence"] = 0.0
                fields[idx]["selector"] = None
                fields[idx]["fallback_selectors"] = []
                validated.append(fields[idx])
            else:
                validated.append(result)

        self.log.info(
            "source_validation_complete",
            validated_count=sum(1 for v in validated if v.get("confidence", 0) > 0),
        )
        return validated

    async def _validate_single_field(
        self,
        field: dict[str, Any],
        html_content: str,
        json_content: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate selectors for one field and test them against content.

          Returns the field dict enriched with:
          - selector: Best working selector string
          - selector_type: "xpath" / "css" / "jsonpath"
          - fallback_selectors: List of alternative selectors
          - confidence: 0.0 - 1.0
          """

        source_type = field.get("source_type", "html")
        sample_value = str(field.get("sample_value", ""))

        content_snippet: str
        if source_type == "json":
            content_snippet = json.dumps(json_content, indent=2, default=str)[:6000]
        else:
            content_snippet = html_content[:6000]

        user_message = (
            f"Field name: {field.get('name')}\n"
            f"Field type: {field.get('type')}\n"
            f"Sample value: {sample_value}\n"
            f"Source type: {source_type}\n\n"
            f"Content:\n```\n{content_snippet}\n```"
        )

        response = await self.call_llm(
            system_prompt=SOURCE_VALIDATION_PROMPT,
            user_message=user_message,
            max_tokens=2048,
            temperature=0.0,
        )

        selector_info = self.parse_json_response(response)
        selectors: list[dict[str, str]] = selector_info.get("selectors", [])

        best_selector: str | None = None
        best_type: str | None = None
        best_confidence: float = 0.0
        fallbacks: list[dict[str, str]] = []

        for sel in selectors:
            sel_value = sel.get("selector", "")
            sel_type = sel.get("type", "xpath")

            matched = await self._test_selector(
                sel_value, sel_type, html_content, json_content, sample_value
            )

            if matched and best_selector is None:
                best_selector = sel_value
                best_type = sel_type
                best_confidence = 1.0
            elif matched:
                fallbacks.append({"selector": sel_value, "type": sel_type})
            else:
                fallbacks.append({"selector": sel_value, "type": sel_type, "untested": True})

        if best_selector is None and fallbacks:
            first_fb = fallbacks.pop(0)
            best_selector = first_fb["selector"]
            best_type = first_fb["type"]
            best_confidence = 0.3

        field["selector"] = best_selector
        field["selector_type"] = best_type
        field["fallback_selectors"] = fallbacks
        field["confidence"] = best_confidence
        return field

    @staticmethod
    async def _test_selector(
        selector: str,
        selector_type: str,
        html_content: str,
        json_content: dict[str, Any],
        expected_sample: str,
    ) -> bool:
        """Test whether a selector extracts the expected sample value."""
        try:
            result = test_selector(
                selector=selector,
                selector_type=selector_type,
                html_content=html_content,
                json_content=json_content,
            )
            if result is None:
                return False
            return expected_sample in str(result)
        except Exception:  # noqa: BLE001
            return False