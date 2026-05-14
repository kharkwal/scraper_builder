"""Field-name normalisation, type detection, and deduplication."""

from __future__ import annotations

import re
from typing import Any


def normalize_field_name(name: str) -> str:
    """Convert an arbitrary label to `snake_case`.

    Examples::

        >>> normalize_field_name("Product Price (USD)")
        'product_price_usd'
        >>> normalize_field_name("firstName")
        'first_name'
    """
    # Insert underscore before uppercase letters in camelCase
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    # Replace non-alphanumeric with underscore
    name = re.sub(r"[^a-zA-Z0-9]", "_", name)
    # Collapse underscores and strip
    name = re.sub(r"_+", "_", name).strip("_").lower()
    return name or "field"


def detect_field_type(value: str) -> str:
    """Detect the data type of a sample *value* string.

    Returns one of: ``"boolean"``, ``"number"``, ``"date"``, ``"email"``,
    ``"url"``, or ``"string"``.
    """
    if not isinstance(value, str):
        value = str(value)

    stripped = value.strip().lower()

    # Boolean
    if stripped in {"true", "false", "yes", "no", "1", "0"}:
        return "boolean"

    # Number (int or float, including negatives and comma-separated thousands)
    cleaned = stripped.replace(",", "")
    if re.fullmatch(r"-?\d+(\.\d+)?", cleaned):
        return "number"

    # Email
    if re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", stripped):
        return "email"

    # URL
    if re.fullmatch(r"https?://\S+", stripped):
        return "url"

    # Date - common patterns
    date_patterns = [
        r"\d{4}-\d{2}-\d{2}",                    # 2024-01-31
        r"\d{2}/\d{2}/\d{4}",                    # 01/31/2024
        r"\d{2}-\d{2}-\d{4}",                    # 31-01-2024
        r"\w+ \d{1,2},? \d{4}",                  # January 31, 2024
        r"\d{1,2} \w+ \d{4}",                    # 31 January 2024
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}",  # ISO 8601
    ]
    for pattern in date_patterns:
        if re.fullmatch(pattern, stripped):
            return "date"

    return "string"


def deduplicate_fields(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove duplicate field entries by normalised name.

    Keeps the first occurrence of each unique normalised name.
    """
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []

    for fld in fields:
        raw_name: str = fld.get("name", fld.get("field_key", ""))
        key = normalize_field_name(raw_name)
        if key not in seen:
            seen.add(key)
            unique.append(fld)

    return unique