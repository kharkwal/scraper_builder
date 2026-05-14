"""Utilities for extracting structured data from LLM text responses."""

from __future__ import annotations

import json
import re
from typing import Any


def extract_json(text: str) -> dict[str, Any]:
    """Extract a JSON object from an LLM response.

    Handles the following formats:
    - Fenced ```json ... ``` blocks
    - Raw JSON objects `{ ... }`
    - JSON embedded in surrounding prose

    Raises `ValueError` when no valid JSON object can be found.
    """

    # 1. Try fenced json code block
    fenced = re.search(pattern=r"```json\s*\n?(.*?)\n?\s*```", string=text, flags=re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))

    # 2. Try generic fenced code block
    generic_fenced = re.search(pattern=r"```\s*\n?(.*?)\n?\s*```", string=text, flags=re.DOTALL)
    if generic_fenced:
        candidate = generic_fenced.group(1).strip()
        if candidate.startswith("{"):
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

    # 3. Try to find outermost { ... }
    start = text.find("{")
    if start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start : i + 1])
                    except json.JSONDecodeError:
                        break

    # 4. Last resort: try the entire string
    try:
        result = json.loads(text)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    raise ValueError("Could not extract a JSON object from the LLM response.")


def extract_code(text: str, language: str = "python") -> str:
    """Extract a code block for the given language from an LLM response.

    Falls back to a generic fenced block, then returns the full text
    stripped of markdown fences if nothing else matches.
    """

    # 1. Language-specific fenced block
    pattern = rf"``` {re.escape(language)}\s*\n?(.*?)\n?\s*```"
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()

    # 2. Generic fenced block
    generic = re.search(pattern=r"```\s*\n?(.*?)\n?\s*```", string=text, flags=re.DOTALL)
    if generic:
        return generic.group(1).strip()

    # 3. Return the raw text (strip stray triple backticks)
    return text.replace("```", "").strip()


def extract_json_array(text: str) -> list[Any]:
    """Extract a JSON array from an LLM response.

    Handles fenced blocks and raw `[ ... ]` arrays.

    Raises `ValueError` when no valid JSON array can be found.
    """

    # 1. Fenced json block
    fenced = re.search(pattern=r"```json\s*\n?(.*?)\n?\s*```", string=text, flags=re.DOTALL)
    if fenced:
        parsed = json.loads(fenced.group(1))
        if isinstance(parsed, list):
            return parsed

    # 2. Generic fenced block
    generic_fenced = re.search(pattern=r"```\s*\n?(.*?)\n?\s*```", string=text, flags=re.DOTALL)
    if generic_fenced:
        candidate = generic_fenced.group(1).strip()
        if candidate.startswith("["):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, list):
                    return parsed
            except json.JSONDecodeError:
                pass

    # 3. Find outermost [ ... ]
    start = text.find("[")
    if start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "[":
                depth += 1
            elif text[i] == "]":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = json.loads(text[start : i + 1])
                        if isinstance(parsed, list):
                            return parsed
                    except json.JSONDecodeError:
                        break

    # 4. Full text attempt
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
    except json.JSONDecodeError:
        pass

    raise ValueError("Could not extract a JSON array from the LLM response.")