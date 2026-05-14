"""Tests for the FileCache utility."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from backend.utils.cache import FileCache


class TestFileCache:
    """Tests for :class:`FileCache`."""

    def test_set_and_get(self, tmp_path: Path) -> None:
        """Stored values can be retrieved before expiry."""
        cache = FileCache(cache_dir=tmp_path, default_ttl=60)
        cache.set("greeting", "hello")
        assert cache.get("greeting") == "hello"

    def test_get_missing_key(self, tmp_path: Path) -> None:
        """Requesting a key that was never set returns None."""
        cache = FileCache(cache_dir=tmp_path, default_ttl=60)
        assert cache.get("nonexistent") is None

    def test_cache_expiry(self, tmp_path: Path) -> None:
        """Values expire after the TTL elapses."""
        cache = FileCache(cache_dir=tmp_path, default_ttl=1)
        cache.set("temp", "value")
        assert cache.get("temp") == "value"
        time.sleep(1.5)
        assert cache.get("temp") is None

    def test_invalidate(self, tmp_path: Path) -> None:
        """Explicitly invalidated keys are removed."""
        cache = FileCache(cache_dir=tmp_path, default_ttl=60)
        cache.set("key", "val")
        cache.invalidate("key")
        assert cache.get("key") is None

    def test_clear(self, tmp_path: Path) -> None:
        """Clearing the cache removes all entries."""
        cache = FileCache(cache_dir=tmp_path, default_ttl=60)
        cache.set("a", "1")
        cache.set("b", "2")
        cache.clear()
        assert cache.get("a") is None
        assert cache.get("b") is None