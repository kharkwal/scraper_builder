"""Tests for the ScriptGeneratorAgent."""
from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.agents.script_generator import ScriptGeneratorAgent


class TestScriptGeneratorAgent:
    """Tests for :class:`ScriptGeneratorAgent`."""

    @pytest.mark.asyncio()
    async def test_generate_basic_script(
        self,
        mock_llm_client: MagicMock,
        sample_parser_config: dict[str, Any],
        sample_network_logs: dict[str, Any],
    ) -> None:
        """Agent generates a syntactically valid Python scraper script."""
        script_code: str = (
            "#!/usr/bin/env python3\n"
            '"""Auto-generated scraper."""\n'
            "import requests\n\n"
            "def main() -> None:\n"
            "    session = requests.Session()\n"
            '    response = session.get("https://example.com/products")\n'
            "    response.raise_for_status()\n"
            "    print(response.text[:200])\n\n"
            'if __name__ == "__main__":\n'
            "    main()\n"
        )
        
        mock_llm_client.complete = AsyncMock(
            return_value=f"```python\n{script_code}```\n"
        )

        agent = ScriptGeneratorAgent(llm_client=mock_llm_client)
        result: str = await agent.generate_script(
            domain="example.com",
            fields=[
                {
                    "name": "product_name",
                    "selector": "//td[@class='product-name']/text()",
                    "selector_type": "xpath",
                }
            ],
            network_logs=sample_network_logs,
            parser_config=sample_parser_config,
        )

        assert "import requests" in result
        assert "def main" in result

    def test_extract_network_patterns(
        self,
        mock_llm_client: MagicMock,
        sample_network_logs: dict[str, Any],
    ) -> None:
        """extract_network_patterns identifies API endpoints and pagination."""
        agent = ScriptGeneratorAgent(llm_client=mock_llm_client)
        patterns: dict[str, Any] = agent.extract_network_patterns(
            sample_network_logs
        )

        assert "api_endpoints" in patterns
        assert "pagination_type" in patterns
        assert len(patterns["api_endpoints"]) > 0