"""File-based cache with TTL expiry and SHA-256 key hashing."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import structlog

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)


class FileCache:
    """A simple file-system cache that stores JSON values with a TTL."""

    def __init__(self, cache_dir: Path) -> None:
        self._cache_dir = cache_dir
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    # -- public API -----------------------------------------------------------

    def get(self, key: str) -> dict[str, Any] | None:
        """Return the cached value for *key*, or ``None`` if missing/expired."""
        path = self._key_path(key)
        if not path.exists():
            return None

        try:
            wrapper = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            logger.warning(event="cache_read_error", key=key)
            return None

        if self._is_expired(wrapper):
            logger.debug(event="cache_expired", key=key)
            return None

        logger.debug(event="cache_hit", key=key)
        return wrapper.get("value")

    def set(self, key: str, value: dict[str, Any], ttl_hours: int = 24) -> None:
        """Store *value* under *key* with the given TTL (in hours)."""
        wrapper: dict[str, Any] = {
            "timestamp": time.time(),
            "ttl_seconds": ttl_hours * 3600,
            "value": value,
        }

        path = self._key_path(key)
        path.write_text(
            json.dumps(wrapper, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        logger.debug(event="cache_set", key=key, ttl_hours=ttl_hours)

    def is_valid(self, key: str) -> bool:
        """Return ``True`` if a non-expired entry exists for *key*."""
        return self.get(key) is not None

    def invalidate(self, key: str) -> None:
        """Delete the cache file for *key* if it exists."""
        path = self._key_path(key)
        if path.exists():
            path.unlink()
            logger.debug(event="cache_invalidated", key=key)

    def clear(self) -> None:
        """Remove **all** cache files in the cache directory."""
        count = 0
        for child in self._cache_dir.iterdir():
            if child.is_file() and child.suffix == ".json":
                child.unlink()
                count += 1
        logger.info(event="cache_cleared", files_removed=count)

    # -- internals ------------------------------------------------------------

    def _key_path(self, key: str) -> Path:
        hashed = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self._cache_dir / f"{hashed}.json"

    @staticmethod
    def _is_expired(wrapper: dict[str, Any]) -> bool:
        ts: float = wrapper.get("timestamp", 0.0)
        ttl: float = wrapper.get("ttl_seconds", 0.0)
        return time.time() > ts + ttl