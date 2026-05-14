"""Tests for the FieldDiscoveryAgent."""
from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.agents.field_discovery import FieldDiscoveryAgent


class TestFieldDiscoveryAgent:
    """Tests for :class:`FieldDiscoveryAgent`."""

    @pytest.mark.asyncio()
    async def test_discover_fields_from_html(
        self, mock_llm_client: MagicMock, sample_html: str
    ) -> None:
        """Agent discovers fields when given HTML content."""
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

        agent = FieldDiscoveryAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = await agent.discover_fields(
            html_responses=[sample_html],
            json_responses=[],
            actions_summary="Navigated to products page",
        )

        assert len(fields) >= 1
        names: list[str] = [f["name"] for f in fields]
        assert "product_name" in names

    @pytest.mark.asyncio()
    async def test_discover_fields_from_json(
        self, 
        mock_llm_client: MagicMock, 
        sample_json_response: dict[str, Any]
    ) -> None:
        """Agent discovers fields when given JSON API response."""
        mock_llm_client.complete = AsyncMock(
            return_value=json.dumps(
                [
                    {
                        "name": "name",
                        "type": "text",
                        "sample_value": "Widget A",
                        "source_type": "json",
                    },
                    {
                        "name": "price",
                        "type": "number",
                        "sample_value": "29.99",
                        "source_type": "json",
                    },
                ]
            )
        )

        agent = FieldDiscoveryAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = await agent.discover_fields(
            html_responses=[],
            json_responses=[sample_json_response],
            actions_summary="Loaded products API endpoint",
        )

        assert len(fields) >= 1
        names: list[str] = [f["name"] for f in fields]
        assert "name" in names

    @pytest.mark.asyncio()
    async def test_discover_fields_empty_input(
        self,
        mock_llm_client: MagicMock,
    ) -> None:
        """Agent returns an empty list when given no content."""
        mock_llm_client.complete = AsyncMock(return_value="[]")

        agent = FieldDiscoveryAgent(llm_client=mock_llm_client)
        fields: list[dict[str, Any]] = await agent.discover_fields(
            html_responses=[],
            json_responses=[],
            actions_summary="No actions recorded",
        )

        assert fields == []