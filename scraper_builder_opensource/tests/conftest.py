"""Shared pytest fixtures for the Web Scraper Builder test suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES_DIR: Path = Path(__file__).parent / "fixtures"


# -----------------------------------------------------------------------------
# Sample data fixtures
# -----------------------------------------------------------------------------


@pytest.fixture()
def sample_actions() -> dict[str, Any]:
    """Return sample browser actions captured during a recording session."""
    return {
        "session_id": "test-session-001",
        "url": "https://example.com/products",
        "actions": [
            {
                "type": "navigate",
                "url": "https://example.com/products",
                "timestamp": 1700000000,
            },
            {
                "type": "click",
                "selector": "#load-more",
                "timestamp": 1700000002,
            },
            {
                "type": "scroll",
                "x": 0,
                "y": 800,
                "timestamp": 1700000004,
            },
        ],
    }


@pytest.fixture()  # 5 usages
def sample_network_logs() -> dict[str, Any]:
    """Return sample network logs captured during a recording session."""
    return {
        "session_id": "test-session-001",
        "requests": [
            {
                "url": "https://example.com/products",
                "method": "GET",
                "status": 200,
                "content_type": "text/html",
                "headers": {
                    "User-Agent": "Mozilla/5.0",
                    "Accept": "text/html",
                },
                "response_size": 45000,
                "timing_ms": 320,
            },
            {
                "url": "https://example.com/api/products?page=1",
                "method": "GET",
                "status": 200,
                "content_type": "application/json",
                "headers": {
                    "User-Agent": "Mozilla/5.0",
                    "Accept": "application/json",
                },
                "response_body": json.dumps(
                    {
                        "products": [
                            {"id": 1, "name": "Widget A", "price": 29.99},
                            {"id": 2, "name": "Widget B", "price": 49.99},
                        ],
                        "total": 50,
                        "page": 1,
                        "next_page": "/api/products?page=2",
                    }
                ),
                "response_size": 1200,
                "timing_ms": 150,
            },
            {
                "url": "https://example.com/api/products?page=2",
                "method": "GET",
                "status": 200,
                "content_type": "application/json",
                "headers": {},
                "response_body": json.dumps(
                    {
                        "products": [
                            {"id": 3, "name": "Widget C", "price": 19.99},
                        ],
                        "total": 50,
                        "page": 2,
                        "next_page": None,
                    }
                ),
                "response_size": 800,
                "timing_ms": 140,
            },
        ],
    }


@pytest.fixture()  # 2 usages
def sample_parser_config() -> dict[str, Any]:
    """Return a sample parser configuration produced by the pipeline."""
    return {
        "url_pattern": "https://example.com/api/products?page={page}",
        "selectors": {
            "name": {"selector": "$.products[*].name", "type": "jsonpath"},
            "price": {"selector": "$.products[*].price", "type": "jsonpath"},
        },
        "pagination_type": "offset",
        "auth_type": "none",
        "output_format": "csv",
    }


@pytest.fixture()  # 21 usages
def sample_html() -> str:
    """Return a sample HTML page containing product data."""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head><title>Products</title></head>\n"
        "<body>\n"
        '<table id="product-table">\n'
        "  <thead>\n"
        "    <tr><th>Name</th><th>Price</th><th>Description</th></tr>\n"
        "  </thead>\n"
        "  <tbody>\n"
        '    <tr class="product-row">\n'
        '      <td class="product-name">Widget A</td>\n'
        '      <td class="product-price">$29.99</td>\n'
        '      <td class="product-desc">A high-quality widget</td>\n'
        "    </tr>\n"
        '    <tr class="product-row">\n'
        '      <td class="product-name">Widget B</td>\n'
        '      <td class="product-price">$49.99</td>\n'
        '      <td class="product-desc">Premium widget with extras</td>\n'
        "    </tr>\n"
        '    <tr class="product-row">\n'
        '      <td class="product-name">Widget C</td>\n'
        '      <td class="product-price">$19.99</td>\n'
        '      <td class="product-desc">Budget-friendly widget</td>\n'
        "    </tr>\n"
        "  </tbody>\n"
        "</table>\n"
        "</body>\n"
        "</html>"
    )


@pytest.fixture()  # 9 usages
def sample_json_response() -> dict[str, Any]:
    """Return a sample JSON API response with product data."""
    return {
        "products": [
            {
                "id": 1,
                "name": "Widget A",
                "price": 29.99,
                "currency": "USD",
                "description": "A high-quality widget",
                "in_stock": True,
            },
            {
                "id": 2,
                "name": "Widget B",
                "price": 49.99,
                "currency": "USD",
                "description": "Premium widget with extras",
                "in_stock": True,
            },
            {
                "id": 3,
                "name": "Widget C",
                "price": 19.99,
                "currency": "USD",
                "description": "Budget-friendly widget",
                "in_stock": False,
            },
        ],
        "total": 3,
        "page": 1,
        "per_page": 25,
        "next_page": None,
    }


# -----------------------------------------------------------------------------
# Temporary directory fixture
# -----------------------------------------------------------------------------


@pytest.fixture()  # 1 usage
def tmp_project_dir(tmp_path: Path) -> Path:
    """Create a temporary directory structure mimicking a project."""
    project_dir: Path = tmp_path / "test_project"
    project_dir.mkdir()
    (project_dir / "actions.json").write_text(data="{}", encoding="utf-8")
    (project_dir / "network_logs.json").write_text(data="{}", encoding="utf-8")
    return project_dir


# -----------------------------------------------------------------------------
# Mock LLM client
# -----------------------------------------------------------------------------


@pytest.fixture()  # 31 usages
def mock_llm_client() -> MagicMock:
    """Return a mocked AnthropicClient that returns predefined responses.

    The mock's ``complete`` method is an :class:`~unittest.mock.AsyncMock`
    whose ``return_value`` can be overridden per-test. The default
    response is a JSON object describing a single text field.
    """
    client: MagicMock = MagicMock()
    client.complete = AsyncMock(
        return_value=json.dumps(
            [
                {
                    "name": "product_name",
                    "type": "text",
                    "sample_value": "Widget A",
                    "source_type": "html",
                }
            ]
        )
    )
    return client