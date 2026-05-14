"""File I/O utilities with safe filename handling."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import structlog

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)


def read_json(path: Path) -> dict[str, Any]:
    """Read and parse a JSON file.

    Raises ``FileNotFoundError`` or ``json.JSONDecodeError`` on failure.
    """
    text = path.read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(text)
    logger.debug(event="read_json", path=str(path), size=len(text))
    return data


def write_json(path: Path, data: dict[str, Any]) -> None:
    """Write *data* as pretty-printed JSON to *path*.

    Parent directories are created automatically.
    """
    ensure_dir(path.parent)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    logger.debug(event="write_json", path=str(path), size=len(text))


def read_text(path: Path) -> str:
    """Read the full contents of a text file."""
    content = path.read_text(encoding="utf-8")
    logger.debug(event="read_text", path=str(path), size=len(content))
    return content


def write_text(path: Path, content: str) -> None:
    """Write *content* to a text file.

    Parent directories are created automatically.
    """
    ensure_dir(path.parent)
    path.write_text(content, encoding="utf-8")
    logger.debug(event="write_text", path=str(path), size=len(content))


def safe_filename(name: str) -> str:
    """Sanitise *name* so it is safe to use as a filename.

    * Unicode is normalised to NFKD and non-ASCII chars are stripped.
    * Path-traversal components ('..', '/', '\\') are removed.
    * Only alphanumerics, hyphens, underscores, and dots are kept.
    * Leading dots are stripped to prevent hidden files.
    * An empty result is replaced with '"unnamed"'.
    """
    # Normalise unicode
    name = unicodedata.normalize("NFKD", name).encode(encoding="ascii", errors="ignore").decode("ascii")

    # Remove path separators and traversal
    name = name.replace("..", "").replace("/", "").replace("\\", "")

    # Keep only safe characters
    name = re.sub(pattern=r"[^\w.\-]", repl="_", name)

    # Strip leading dots
    name = name.lstrip(".")

    # Collapse repeated underscores
    name = re.sub(pattern=r"_+", repl="_", name).strip("_")

    return name or "unnamed"


def ensure_dir(path: Path) -> Path:
    """Create *path* (and parents) if it does not exist. Returns *path*."""
    path.mkdir(parents=True, exist_ok=True)
    return path