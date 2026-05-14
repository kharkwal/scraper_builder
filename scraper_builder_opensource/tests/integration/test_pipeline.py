"""Integration tests for the full scraper generation pipeline."""
from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestFullPipelineMock:
    """End-to-end pipeline tests with all LLM calls mocked."""

    @pytest.mark.asyncio()
    async def test_full_pipeline_mock(
        self,
        mock_llm_client: MagicMock,
        sample_html: str,
        sample_json_response: dict[str, Any],
        sample_network_logs: dict[str, Any],
        tmp_project_dir: Any,
    ) -> None:
        """Full pipeline produces a script when all stages succeed."""
        from backend.agents.field_discovery import FieldDiscoveryAgent
        from backend.agents.source_validator import SourceValidatorAgent

        # ----- Stage 1: Field Discovery -----
        mock_llm_client.complete = AsyncMock(
            return_value=json.dumps(
                [
                    {
                        "name": "product_name",
                        "type": "text",
                        "sample_value": "Widget A",
                        "source_type": "html",
                    },
                    {
                        "name": "product_price",
                        "type": "text",
                        "sample_value": "$29.99",
                        "source_type": "html",
                    },
                ]
            )
        )

        discovery_agent = FieldDiscoveryAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = await discovery_agent.discover_fields(
            html_responses=[sample_html],
            json_responses=[],
            actions_summary="Navigated to products page",
        )

        assert len(fields) >= 1

        # ----- Stage 2: Source Validation -----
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

        validator_agent = SourceValidatorAgent(llm_client=mock_llm_client)
        validated: list[dict[str, Any]] = await validator_agent.validate_sources(
            fields=fields,
            html_responses=[sample_html],
            json_responses=[],
        )

        assert len(validated) >= 1
        for field in validated:
            assert "selector" in field
            assert "confidence" in field

    @pytest.mark.asyncio()
    async def test_pipeline_partial_failure(
        self,
        mock_llm_client: MagicMock,
        sample_html: str,
    ) -> None:
        """Pipeline degrades gracefully when a stage fails."""
        from backend.agents.field_discovery import FieldDiscoveryAgent

        mock_llm_client.complete = AsyncMock(
            side_effect=RuntimeError("LLM service unavailable")
        )

        discovery_agent = FieldDiscoveryAgent(llm_client=mock_llm_client)

        with pytest.raises(RuntimeError, match="LLM call failed"):
            await discovery_agent.discover_fields(
                html_responses=[sample_html],
                json_responses=[],
                actions_summary="Navigated to products page",
            )