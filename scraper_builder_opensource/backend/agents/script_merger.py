"""Agent for intelligently merging script fixes into original scripts."""

from __future__ import annotations

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import SCRIPT_MERGE_PROMPT


class ScriptMergerAgent(BaseAgent):
    """Merge a fix script into the original script while preserving structure."""

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
    ) -> None:
        super().__init__(llm_client, logger)

    async def merge_fix(
        self,
        original_script: str,
        fix_script: str,
    ) -> str:
        """
        Merge *fix_script* into *original_script* using Claude.

        The LLM is instructed to preserve the overall structure of the
        original script while incorporating the necessary changes from
        the fix.

        Returns the merged script code.
        """
        self.log.info(
            "script_merge_start",
            original_length=len(original_script),
            fix_length=len(fix_script),
        )

        user_message = (
            "## Original Script\n"
            f"```python\n{original_script}\n```\n\n"
            "## Fix Script\n"
            f"```python\n{fix_script}\n```\n\n"
            "Merge the fix into the original script. Preserve the original "
            "script's structure, imports, and coding style. Only apply the "
            "minimal changes needed to incorporate the fix. Return the "
            "complete merged script."
        )

        response = await self.call_llm(
            system_prompt=SCRIPT_MERGE_PROMPT,
            user_message=user_message,
            max_tokens=8192,
            temperature=0.0,
        )

        merged = self.parse_code_response(response)
        self.log.info("script_merge_complete", merged_length=len(merged))
        return merged