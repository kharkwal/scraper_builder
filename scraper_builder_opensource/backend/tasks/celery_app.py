"""Celery application and async tasks for script generation and testing."""

from __future__ import annotations

import asyncio
import os

from celery import Celery

from backend.config.settings import Settings
from backend.agents.manager import AgentManager

# --------------------------------------------------------------------------
# Celery app configuration
# --------------------------------------------------------------------------

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    main="wsb_tasks",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    result_expires=3600,
)

# --------------------------------------------------------------------------
# Helper
# --------------------------------------------------------------------------

def _run_async(coro):
    """Run an async coroutine in a fresh event loop (Celery workers are sync)."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()

# --------------------------------------------------------------------------
# Tasks
# --------------------------------------------------------------------------

@celery_app.task(bind=True, name="wsb.generate_script")
def generate_script_task(self, project_name: str, domain: str, skip_testing: bool = False):
    """Run the full generation pipeline and report progress via task state."""
    settings = Settings()
    manager = AgentManager(settings=settings)

    def on_progress(stage: str, percent: float, message: str) -> None:
        self.update_state(
            state="PROGRESS",
            meta={
                "stage": stage,
                "progress_percent": percent,
                "message": message,
            },
        )

    result = _run_async(
        manager.run_pipeline(
            project_name=project_name,
            domain=domain,
            skip_testing=skip_testing,
            progress_callback=on_progress,
        )
    )

    return result if isinstance(result, dict) else {"status": "completed"}


@celery_app.task(bind=True, name="wsb.test_script")
def test_script_task(self, project_name: str, domain: str):
    """Run the test-and-fix loop and report progress via task state."""
    settings = Settings()
    manager = AgentManager(settings=settings)

    def on_progress(stage: str, percent: float, message: str) -> None:
        self.update_state(
            state="PROGRESS",
            meta={
                "stage": stage,
                "progress_percent": percent,
                "message": message,
            },
        )

    result = _run_async(
        manager.run_pipeline(
            project_name=project_name,
            domain=domain,
            stages=["test"],
            progress_callback=on_progress,
        )
    )

    return result if isinstance(result, dict) else {"status": "completed", "success": True}