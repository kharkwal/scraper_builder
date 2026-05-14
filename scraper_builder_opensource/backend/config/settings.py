"""Application settings loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """WSB configuration. Values come from environment or .env file."""

    anthropic_api_key: str = ""
    wsb_model: str = "claude-sonnet-4-20250514"
    wsb_max_tokens: int = 4096
    wsb_temperature: float = 0.0

    wsb_host: str = "0.0.0.0"
    wsb_port: int = 8000
    wsb_frontend_port: int = 3000

    wsb_projects_dir: str = "./projects"
    wsb_output_dir: str = "./output"

    redis_url: str = "redis://localhost:6379/0"

    log_level: str = "INFO"
    log_format: str = "json"

    max_fix_attempts: int = 6
    subprocess_timeout: int = 120

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}