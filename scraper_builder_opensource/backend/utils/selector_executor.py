"""Execute CSS, XPath, and JSONPath selectors against content."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog
from bs4 import BeautifulSoup
from jsonpath_ng import parse as jsonpath_parse
from lxml import etree

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)


@dataclass
class SelectorResult:
    """Outcome of a selector test."""

    values: list[Any] = field(default_factory=list)
    count: int = 0
    success: bool = False
    error: str = ""


def execute_xpath(html_content: str, xpath: str) -> list[str]:
    """Evaluate an XPath expression against *html_content* using lxml.

    Returns a list of matching text strings.
    """
    try:
        tree = etree.HTML(html_content)
        if tree is None:
            return []
        
        results = tree.xpath(xpath)
        
        # Normalise: elements -> their text_content(), strings stay as-is
        output: list[str] = []
        for item in results:
            if isinstance(item, etree._Element):
                text = item.text_content()
            else:
                text = str(item)
            output.append(text.strip())
        
        return output
    except etree.XPathError as exc:
        logger.warning(event="xpath_error", xpath=xpath, error=str(exc))
        return []


def execute_css(html_content: str, css_selector: str) -> list[str]:
    """Evaluate a CSS selector against *html_content* using BeautifulSoup.

    Returns a list of matching element text strings.
    """
    try:
        soup = BeautifulSoup(html_content, features="lxml")
        elements = soup.select(css_selector)
        return [el.get_text(strip=True) for el in elements]
    except Exception as exc:
        logger.warning(event="css_error", selector=css_selector, error=str(exc))
        return []


def execute_jsonpath(json_data: dict[str, Any] | list[Any], jsonpath_expr: str) -> list[Any]:
    """Evaluate a JSONPath expression against *json_data*.

    Returns a list of matched values.
    """
    try:
        expression = jsonpath_parse(jsonpath_expr)
        matches = expression.find(json_data)
        return [m.value for m in matches]
    except Exception as exc:
        logger.warning(event="jsonpath_error", expr=jsonpath_expr, error=str(exc))
        return []


def test_selector(
    content: str | dict[str, Any] | list[Any],
    selector: str,
    selector_type: str,
) -> SelectorResult:
    """Test a selector against the given content.

    Parameters
    ----------
    content:
        HTML string (for css/xpath) or parsed JSON (for jsonpath).
    selector:
        The selector expression.
    selector_type:
        One of "css", "xpath", or "jsonpath".
    """
    result = SelectorResult()
    try:
        if selector_type == "xpath":
            if not isinstance(content, str):
                result.error = "XPath requires HTML string content."
                return result
            result.values = execute_xpath(content, selector)

        elif selector_type == "css":
            if not isinstance(content, str):
                result.error = "CSS selector requires HTML string content."
                return result
            result.values = execute_css(content, selector)

        elif selector_type == "jsonpath":
            if isinstance(content, str):
                result.error = "JSONPath requires parsed JSON content (dict or list)."
                return result
            result.values = execute_jsonpath(content, selector)

        else:
            result.error = f"Unknown selector_type: {selector_type}"
            return result

        result.count = len(result.values)
        result.success = result.count > 0

    except Exception as exc:
        result.error = str(exc)

    return result