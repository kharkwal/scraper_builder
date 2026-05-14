"""FastAPI dependency injection helpers."""

from __future__ import annotations

from functools import lru_cache

import redis

from backend.config.settings import Settings
from backend.agents.manager import AgentManager


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the application settings singleton."""
    return Settings()


@lru_cache(maxsize=1)
def get_agent_manager() -> AgentManager:
    """Return a cached AgentManager instance."""
    settings = get_settings()
    return AgentManager(settings=settings)


@lru_cache(maxsize=1)
def get_redis() -> redis.Redis:
    """Return a cached Redis client instance."""
    settings = get_settings()
    return redis.Redis.from_url(
        settings.redis_url,
        decode_responses=True,
    )