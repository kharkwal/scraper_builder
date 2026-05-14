"""Script generation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_settings
from backend.api.schemas import (
    ErrorResponse,
    GenerateRequest,
    GenerateResponse,
    ProgressResponse,
)
from backend.config.settings import Settings
from backend.tasks.celery_app import generate_script_task

router = APIRouter(prefix="/api/generate", tags=["generate"])


@router.post(
    path="",
    response_model=GenerateResponse,
    responses={400: {"model": ErrorResponse}},
)
async def start_generation(
    body: GenerateRequest,
    settings: Settings = Depends(get_settings),
) -> GenerateResponse:
    """Queue a scraper-script generation task."""
    task = generate_script_task.delay(
        project_name=body.project_name,
        domain=body.domain,
        skip_testing=body.skip_testing,
    )
    return GenerateResponse(task_id=task.id, status="queued")


@router.get(
    path="/progress/{task_id}",
    response_model=ProgressResponse,
    responses={404: {"model": ErrorResponse}},
)
async def generation_progress(task_id: str) -> ProgressResponse:
    """Poll the progress of a generation task."""
    result = generate_script_task.AsyncResult(task_id)

    if result.state == "PENDING":
        return ProgressResponse(status="queued")

    if result.state == "PROGRESS":
        meta = result.info or {}
        return ProgressResponse(
            status="in_progress",
            stage=meta.get("stage"),
            progress_percent=meta.get("progress_percent"),
            message=meta.get("message"),
        )

    if result.state == "SUCCESS":
        return ProgressResponse(
            status="completed",
            progress_percent=100,
            result=result.result if isinstance(result.result, dict) else None,
        )

    # FAILURE or REVOKED
    return ProgressResponse(
        status="failed",
        message=str(result.info) if result.info else "Task failed",
    )