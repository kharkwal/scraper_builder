"""Tests for the SourceValidatorAgent."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.agents.source_validator import SourceValidatorAgent


class TestSourceValidatorAgent:
    """Tests for :class:`SourceValidatorAgent`."""

    @pytest.mark.asyncio
    async def test_validate_xpath_selector(
        self, mock_llm_client: MagicMock, sample_html: str
    ) -> None:
        """Agent validates an XPath selector against HTML content."""
        mock_llm_client.complete = AsyncMock(
            return_value=json.dumps(
                {
                    "selectors": [
                        {
                            "selector": "//td[@class='product-name']/text()",
                            "type": "xpath",
                        }
                    ]
                }
            )
        )

        agent = SourceValidatorAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = [
            {
                "name": "product_name",
                "type": "text",
                "sample_value": "Widget A",
                "source_type": "html",
            }
        ]

        validated: list[dict[str, Any]] = await agent.validate_sources(
            fields=fields,
            html_responses=[sample_html],
            json_responses=[],
        )

        assert len(validated) == 1
        assert validated[0]["name"] == "product_name"
        assert "selector" in validated[0]

    @pytest.mark.asyncio
    async def test_validate_jsonpath_selector(
        self,
        mock_llm_client: MagicMock,
        sample_json_response: dict[str, Any],
    ) -> None:
        """Agent validates a JSONPath selector against a JSON response."""
        mock_llm_client.complete = AsyncMock(
            return_value=json.dumps(
                {
                    "selectors": [
                        {
                            "selector": "$.products[*].name",
                            "type": "jsonpath",
                        }
                    ]
                }
            )
        )

        agent = SourceValidatorAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = [
            {
                "name": "name",
                "type": "text",
                "sample_value": "Widget A",
                "source_type": "json",
            }
        ]

        validated: list[dict[str, Any]] = await agent.validate_sources(
            fields=fields,
            html_responses=[],
            json_responses=[sample_json_response],
        )

        assert len(validated) == 1
        assert validated[0]["name"] == "name"

    @pytest.mark.asyncio
    async def test_validate_with_fallback(
        self, mock_llm_client: MagicMock, sample_html: str
    ) -> None:
        """Agent populates fallback_selectors when multiple selectors are returned."""
        mock_llm_client.complete = AsyncMock(
            return_value=json.dumps(
                {
                    "selectors": [
                        {
                            "selector": "//td[@class='product-name']/text()",
                            "type": "xpath",
                        },
                        {
                            "selector": "td.product-name",
                            "type": "css",
                        },
                    ]
                }
            )
        )

        agent = SourceValidatorAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = [
            {
                "name": "product_name",
                "type": "text",
                "sample_value": "Widget A",
                "source_type": "html",
            }
        ]

        validated: list[dict[str, Any]] = await agent.validate_sources(
            fields=fields,
            html_responses=[sample_html],
            json_responses=[],
        )

        assert len(validated) == 1
        assert "fallback_selectors" in validated[0]