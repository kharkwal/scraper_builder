"""Agent for generating safety-limited test versions of scraper scripts."""

from __future__ import annotations

import json
from typing import Any

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import TEST_SCRIPT_GENERATION_PROMPT


class TestScriptGeneratorAgent(BaseAgent):
    """Create a safety-limited version of a scraper script for testing."""

    DEFAULT_LIMITS: dict[str, int] = {
        "max_pages": 2,
        "max_requests": 10,
        "max_execution_seconds": 120,
        "max_records": 50,
    }

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        super().__init__(llm_client, logger)

    async def generate_test_script(
        self,
        original_script: str,
        test_limits: dict[str, Any],
    ) -> str:
        """
        Generate a test-safe version of *original_script*.

        The returned script will have injected limits for max pages,
        max requests, execution time, and record counts. It also adds
        timeout enforcement and graceful-shutdown handling.

        Parameters
        ----------
        original_script:
            The full production scraper script source.
        test_limits:
            Override limits (see ``DEFAULT_LIMITS`` for recognised keys).

        Returns
        -------
        str
            Modified script code with safety limits injected.
        """
        effective_limits = {**self.DEFAULT_LIMITS, **test_limits}

        self.log.info(
            "test_script_generation_start",
            limits=effective_limits,
        )

        user_message = (
            "## Original Scraper Script\n"
            f"```python\n{original_script}\n```\n\n"
            "## Safety Limits to Inject\n"
            f"```json\n{json.dumps(effective_limits, indent=2)}\n```\n\n"
            "Create a modified version of this script that:\n"
            "1. Limits pagination to at most {max_pages} pages\n"
            "2. Makes at most {max_requests} HTTP requests\n"
            "3. Stops after {max_execution_seconds} seconds via a deadline timer\n"
            "4. Collects at most {max_records} records then stops\n"
            "5. Adds signal handling for graceful shutdown (SIGTERM/SIGINT)\n"
            "6. Prints partial results as JSON to stdout on early exit\n"
            "7. Preserves all original extraction logic\n".format(**effective_limits)
        )

        response = await self.call_llm(
            system_prompt=TEST_SCRIPT_GENERATION_PROMPT,
            user_message=user_message,
            max_tokens=8192,
            temperature=0.0,
        )

        test_script = self.parse_code_response(response)
        self.log.info(
            "test_script_generation_complete",
            script_length=len(test_script),
        )

        return test_script