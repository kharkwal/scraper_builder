"""Identify and rank data sources from browser network logs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import structlog

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)

# File extensions that indicate static / non-data resources.
_STATIC_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".css", ".js", ".mjs",
        ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp", ".avif",
        ".woff", ".woff2", ".ttf", ".eot", ".otf",
        ".map", ".br", ".gz",
        ".mp4", ".webm", ".ogg", ".mp3",
    }
)

_STATIC_PATH_SEGMENTS: re.Pattern[str] = re.compile(
    r"/(fonts|icons|images|static|assets|_next/static|chunks)/", re.IGNORECASE
)


@dataclass
class DataSource:
    """A network request that likely contains scrape-worthy data."""

    url: str
    method: str = "GET"
    content_type: str = ""
    response_body: str = ""
    size: int = 0
    is_api: bool = False
    is_html: bool = False


def find_data_sources(network_logs: dict[str, Any]) -> list[DataSource]:
    """Analyse *network_logs* and return ranked :class:`DataSource` entries.

    *network_logs* is expected to have a `"entries"` key containing a
    list of HAR-style request/response objects. Each entry should have at
    least `request.url`, `request.method`, `response.content.mimeType`,
    `response.content.text`, and `response.content.size`.

    Static assets (images, fonts, CSS, JS bundles) are filtered out.
    Results are ranked with JSON/API sources first, then HTML pages.
    """

    entries: list[dict[str, Any]] = network_logs.get("entries", [])
    sources: list[DataSource] = []

    for entry in entries:
        request: dict[str, Any] = entry.get("request", {})
        response: dict[str, Any] = entry.get("response", {})
        content: dict[str, Any] = response.get("content", {})

        url: str = request.get("url", "")
        method: str = request.get("method", "GET").upper()
        mime: str = content.get("mimeType", "")
        body: str = content.get("text", "")
        size: int = content.get("size", 0)

        if _is_static(url, mime):
            continue

        is_api = _is_api_response(url, mime)
        is_html = "html" in mime.lower()

        sources.append(
            DataSource(
                url=url,
                method=method,
                content_type=mime,
                response_body=body,
                size=size,
                is_api=is_api,
                is_html=is_html,
            )
        )

    # Rank: API/JSON first, then HTML, then everything else.
    sources.sort(key=_rank_key)

    # Group related requests (same host + path prefix).
    sources = _deduplicate(sources)

    logger.info("data_sources_found", total=len(sources))
    return sources


# -----------------------------------------------------------------------------
# Internal helpers
# -----------------------------------------------------------------------------


def _is_static(url: str, mime: str) -> bool:
    """Return True if *url* / *mime* looks like a static asset."""
    parsed = urlparse(url)
    path = parsed.path.lower()

    # Check extension
    for ext in _STATIC_EXTENSIONS:
        if path.endswith(ext):
            return True

    # Check path patterns
    if _STATIC_PATH_SEGMENTS.search(path):
        return True

    # Check MIME
    mime_lower = mime.lower()
    if any(
        t in mime_lower
        for t in ("image/", "font/", "audio/", "video/", "text/css", "javascript")
    ):
        return True

    return False


def _is_api_response(url: str, mime: str) -> bool:
    """Return True if the response appears to be a data API."""
    mime_lower = mime.lower()
    if "json" in mime_lower or "xml" in mime_lower:
        return True

    parsed = urlparse(url)
    path = parsed.path.lower()
    if "/api/" in path or path.startswith("/graphql"):
        return True

    return False


def _rank_key(source: DataSource) -> tuple[int, int]:
    """Sort key: lower is better."""
    type_rank = 2  # default
    if source.is_api:
        type_rank = 0
    elif source.is_html:
        type_rank = 1

    # Larger responses are generally more interesting.
    size_rank = -(source.size or 0)
    return (type_rank, size_rank)


def _deduplicate(sources: list[DataSource]) -> list[DataSource]:
    """Remove duplicate URLs, keeping the first occurrence."""
    seen: set[str] = set()
    unique: list[DataSource] = []
    for src in sources:
        if src.url not in seen:
            seen.add(src.url)
            unique.append(src)
    return unique