"""Agent for testing generated scraper scripts and auto-fixing failures."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import structlog

from backend.agents.base import BaseAgent
from backend.llm.client import AnthropicClient
from backend.llm.prompts import SCRIPT_FIX_PROMPT
from backend.utils.io import read_text, write_text
from backend.utils.process_manager import ProcessManager


@dataclass
class TestResult:
    """Outcome of a single script-test run."""

    success: bool
    output_sample: dict[str, Any] | list[Any] | None = None
    issues: list[str] = field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    duration: float = 0.0


class ScriptTesterAgent(BaseAgent):
    """Execute a scraper script, validate its output, and auto-fix errors."""

    def __init__(
        self,
        llm_client: AnthropicClient,
        logger: structlog.BoundLogger | None = None,
        process_manager: ProcessManager | None = None,
    ) -> None:
        super().__init__(llm_client, logger)
        self._pm = process_manager or ProcessManager()

    async def test_script(
        self,
        script_path: Path,
        expected_fields: list[str],
        test_limits: dict[str, Any],
    ) -> TestResult:
        """Run the script and validate its output.

        Parameters
        ----------
        script_path:
            Path to the Python script to execute.
        expected_fields:
            Field names the script output must contain.
        test_limits:
            Safety limits (timeout_seconds, max_output_bytes, etc.).
        """
        self.log.info("script_test_start", script=str(script_path))
        start = time.monotonic()

        timeout = test_limits.get("timeout_seconds", 120)

        run_result = await self._pm.run_script(
            script_path=script_path,
            timeout=timeout,
        )

        duration = time.monotonic() - start
        stdout = run_result.get("stdout", "")
        stderr = run_result.get("stderr", "")
        return_code = run_result.get("returncode", -1)

        issues: list[str] = []
        output_sample: dict[str, Any] | list[Any] | None = None

        if return_code!= 0:
            issues.append(f"Script exited with code {return_code}")
            if stderr:
                issues.append(f"stderr: {stderr[:2000]}")

        if not issues:
            output_sample, parse_issues = self._parse_output(stdout, expected_fields)
            issues.extend(parse_issues)

        success = len(issues) == 0

        self.log.info(
            "script_test_complete",
            success=success,
            duration=round(duration, 2),
            issue_count=len(issues),
        )

        return TestResult(
            success=success,
            output_sample=output_sample,
            issues=issues,
            stdout=stdout[:5000],
            stderr=stderr[:5000],
            duration=duration,
        )

    async def auto_fix(
        self,
        script_code: str,
        error_output: str,
        expected_fields: list[str],
    ) -> str | None:
        """Ask Claude to fix a broken script.

        Returns the corrected script code, or ``None`` if the model
        cannot produce a fix.
        """
        self.log.info("auto_fix_start")

        user_message = (
            "## Current Script\n"
            f"```python\n{script_code}\n```\n\n"
            "## Error Output\n"
            f"```\n{error_output[:3000]}\n```\n\n"
            "## Expected Fields\n"
            f"{json.dumps(expected_fields)}\n\n"
            "Please fix the script so it runs without errors and outputs "
            "the expected fields as JSON."
        )

        try:
            response = await self.call_llm(
                system_prompt=SCRIPT_FIX_PROMPT,
                user_message=user_message,
                max_tokens=8192,
                temperature=0.0,
            )
            fixed = self.parse_code_response(response)
            if fixed and fixed.strip():
                self.log.info("auto_fix_success")
                return fixed
        except Exception as exc: # noqa: BLE001
            self.log.error("auto_fix_failed", error=str(exc))

        return None

    async def test_and_fix_loop(
        self,
        script_path: Path,
        expected_fields: list[str],
        test_limits: dict[str, Any],
        max_attempts: int = 6,
    ) -> TestResult:
        """Iteratively test, fix, and re-test up to *max_attempts* times.

        Returns the final :class:`TestResult`.
        """
        self.log.info("test_fix_loop_start", max_attempts=max_attempts)

        result: TestResult | None = None
        for attempt in range(1, max_attempts + 1):
            result = await self.test_script(script_path, expected_fields, test_limits)
            if result.success:
                self.log.info("test_fix_loop_success", attempt=attempt)
                return result

            self.log.info(
                "test_fix_loop_attempt",
                attempt=attempt,
                issues=result.issues,
            )

            script_code = read_text(script_path)
            error_output = "\n".join(result.issues)
            if result.stderr:
                error_output += f"\n\nStderr:\n{result.stderr}"

            fixed = await self.auto_fix(script_code, error_output, expected_fields)
            if fixed is None:
                self.log.warning("test_fix_loop_no_fix", attempt=attempt)
                break

            write_text(script_path, fixed)

        self.log.info("test_fix_loop_exhausted", attempts=max_attempts)
        return result # type: ignore[return-value]

    # -----------------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------------

    @staticmethod
    def _parse_output(
        stdout: str,
        expected_fields: list[str],
    ) -> tuple[dict[str, Any] | list[Any] | None, list[str]]:
        """Attempt to parse JSON from stdout and check expected fields."""
        issues: list[str] = []
        if not stdout.strip():
            issues.append("Script produced no output")
            return None, issues

        try:
            data = json.loads(stdout.strip())
        except json.JSONDecodeError:
            lines = stdout.strip().splitlines()
            for line in reversed(lines):
                line = line.strip()
                if line.startswith(("{", "[")):
                    try:
                        data = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue
            else:
                issues.append("Output is not valid JSON")
                return None, issues

        sample: dict[str, Any] | list[Any]
        if isinstance(data, list):
            sample = data[:3] if data else []
            if not data:
                issues.append("Output is an empty list")
            else:
                first = data[0]
                if isinstance(first, dict):
                    missing = [f for f in expected_fields if f not in first]
                    if missing:
                        issues.append(f"Missing expected fields: {missing}")
        elif isinstance(data, dict):
            sample = data
            missing = [f for f in expected_fields if f not in data]
            if missing:
                items = data.get("data") or data.get("results") or data.get("items")
                if isinstance(items, list) and items:
                    first = items[0]
                    if isinstance(first, dict):
                        missing = [f for f in expected_fields if f not in first]
                if missing:
                    issues.append(f"Missing expected fields: {missing}")
        else:
            issues.append(f"Unexpected output type: {type(data).__name__}")
            return None, issues

        return sample, issues