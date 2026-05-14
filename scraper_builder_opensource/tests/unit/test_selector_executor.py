"""Tests for the selector executor utility functions."""
from __future__ import annotations

from typing import Any

import pytest

from backend.utils.selector_executor import (
    execute_css,
    execute_jsonpath,
    execute_xpath,
    test_selector,
)


# -----------------------------------------------------------------------------
# XPath tests
# -----------------------------------------------------------------------------

class TestExecuteXpath:
    """Tests for :func:`execute_xpath`."""

    def test_execute_xpath_basic(self, sample_html: str) -> None:
        """XPath selector extracts matching text nodes."""
        results: list[str] = execute_xpath(
            sample_html, "//td[@class='product-name']/text()"
        )
        
        assert len(results) == 3
        assert "Widget A" in results
        assert "Widget B" in results
        assert "Widget C" in results

    def test_execute_xpath_no_match(self, sample_html: str) -> None:
        """XPath that matches nothing returns an empty list."""
        results: list[str] = execute_xpath(
            sample_html, "//div[@class='nonexistent']/text()"
        )
        
        assert results == []


# -----------------------------------------------------------------------------
# CSS tests
# -----------------------------------------------------------------------------

class TestExecuteCss:
    """Tests for :func:`execute_css`."""

    def test_execute_css_basic(self, sample_html: str) -> None:
        """CSS selector extracts matching element text."""
        results: list[str] = execute_css(sample_html, "td.product-name")
        
        assert len(results) == 3
        assert "Widget A" in results


# -----------------------------------------------------------------------------
# JSONPath tests
# -----------------------------------------------------------------------------

class TestExecuteJsonpath:
    """Tests for :func:`execute_jsonpath`."""

    def test_execute_jsonpath_basic(
        self, sample_json_response: dict[str, Any]
    ) -> None:
        """JSONPath selector extracts top-level array values."""
        results: list[Any] = execute_jsonpath(
            sample_json_response, "$.products[*].name"
        )
        
        assert len(results) == 3
        assert "Widget A" in results

    def test_execute_jsonpath_nested(
        self, sample_json_response: dict[str, Any]
    ) -> None:
        """JSONPath selector extracts nested numeric values."""
        results: list[Any] = execute_jsonpath(
            sample_json_response, "$.products[*].price"
        )
        
        assert len(results) == 3
        assert 29.99 in results
        assert 49.99 in results


# -----------------------------------------------------------------------------
# test_selector integration
# -----------------------------------------------------------------------------

class TestTestSelector:
    """Tests for the high-level :func:`test_selector` helper."""

    def test_test_selector_success(self, sample_html: str) -> None:
        """test_selector returns extracted values when the selector matches."""
        result: list[str] | None = test_selector(
            selector="//td[@class='product-name']/text()",
            selector_type="xpath",
            html_content=sample_html,
            json_content={},
        )
        
        assert result is not None
        assert "Widget A" in result

    def test_test_selector_failure(self, sample_html: str) -> None:
        """test_selector returns None when nothing matches."""
        result: list[str] | None = test_selector(
            selector="//span[@class='missing']/text()",
            selector_type="xpath",
            html_content=sample_html,
            json_content={},
        )
        
        assert result is None or result == []