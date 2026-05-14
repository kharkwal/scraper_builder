"""Agent for generating complete Python scraper scripts."""

from __future__ import annotations

import json
from typing import Any

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import SCRIPT_GENERATION_PROMPT


class ScriptGeneratorAgent(BaseAgent):
    """Generate a standalone Python scraper script from parser config and network logs."""

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        super().__init__(llm_client, logger)

    async def generate_script(
        self,
        parser_config: dict[str, Any],
        network_logs: dict[str, Any],
        coding_standards: str,
    ) -> str:
        """
        Generate a complete scraper script.

        Parameters
        ----------
        parser_config:
            Dict describing fields, selectors, URLs, and extraction rules.
        network_logs:
            Captured network requests/responses from the recording session.
        coding_standards:
            Free-text coding guidelines the generated script should follow.

        Returns
        -------
        str
            Complete, runnable Python script.
        """
        self.log.info("script_generation_start")

        network_patterns = self._extract_network_patterns(network_logs)

        user_message = (
            "## Parser Configuration\n"
            f"```json\n{json.dumps(parser_config, indent=2, default=str)}\n```\n\n"
            "## Network Patterns\n"
            f"```json\n{json.dumps(network_patterns, indent=2, default=str)}\n```\n\n"
            "## Coding Standards\n"
            f"{coding_standards}\n"
        )

        response = await self.call_llm(
            system_prompt=SCRIPT_GENERATION_PROMPT,
            user_message=user_message,
            max_tokens=8192,
            temperature=0.0,
        )

        script_code = self.parse_code_response(response)
        self.log.info("script_generation_complete", script_length=len(script_code))
        return script_code

    @staticmethod
    def _extract_network_patterns(
        network_logs: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Analyse network logs to extract auth, pagination, and header patterns.

        Returns a dict with keys:
        - auth: detected authentication info (cookies, tokens, headers)
        - pagination: detected pagination mechanism
        - headers: common/required request headers
        - base_url: most likely base URL
        - request_methods: HTTP methods observed
        """

        requests_list: list[dict[str, Any]] = network_logs.get("requests", [])

        # --- Authentication --------------------------------------------------
        auth_info: dict[str, Any] = {"type": None, "details": {}}
        for req in requests_list:
            headers = req.get("headers", {})
            if isinstance(headers, dict):
                auth_header = headers.get("Authorization") or headers.get("authorization")
                if auth_header:
                    if auth_header.lower().startswith("bearer "):
                        auth_info = {"type": "bearer_token", "details": {"header": "Authorization"}}
                    elif auth_header.lower().startswith("basic "):
                        auth_info = {"type": "basic_auth", "details": {"header": "Authorization"}}
                    else:
                        auth_info = {"type": "custom", "details": {"header": "Authorization"}}
                    break

                cookie = headers.get("Cookie") or headers.get("cookie")
                if cookie:
                    auth_info = {"type": "cookie", "details": {"has_session_cookie": True}}

        # --- Pagination ------------------------------------------------------
        pagination_info: dict[str, Any] = {"type": None, "details": {}}
        urls = [req.get("url", "") for req in requests_list]
        for url in urls:
            lower = url.lower()
            if "page=" in lower or "offset=" in lower or "cursor=" in lower:
                if "page=" in lower:
                    pagination_info = {"type": "page_number", "details": {"param": "page"}}
                elif "offset=" in lower:
                    pagination_info = {"type": "offset", "details": {"param": "offset"}}
                elif "cursor=" in lower:
                    pagination_info = {"type": "cursor", "details": {"param": "cursor"}}
                break

        # --- Headers ---------------------------------------------------------
        common_headers: dict[str, str] = {}
        if requests_list:
            first_headers = requests_list[0].get("headers", {})
            if isinstance(first_headers, dict):
                for key in ("User-Agent", "Accept", "Content-Type", "Referer",
                            "user-agent", "accept", "content-type", "referer"):
                    if key in first_headers:
                        common_headers[key] = first_headers[key]

        # --- Base URL --------------------------------------------------------
        base_url: str | None = None
        if urls:
            from urllib.parse import urlparse

            parsed = urlparse(urls[0])
            base_url = f"{parsed.scheme}://{parsed.netloc}"

        # --- Request methods -------------------------------------------------
        methods = list({req.get("method", "GET").upper() for req in requests_list})

        return {
            "auth": auth_info,
            "pagination": pagination_info,
            "headers": common_headers,
            "base_url": base_url,
            "request_methods": methods,
        }