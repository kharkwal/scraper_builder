"""Testing endpoints for generated scraper scripts."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_settings
from backend.api.schemas import (
    ErrorResponse,
    TestRequest,
    TestResponse,
    TestResultResponse,
)
from backend.config.settings import Settings
from backend.tasks.celery_app import test_script_task

router = APIRouter(prefix="/api/test", tags=["test"])


@router.post(
    path="",
    response_model=TestResponse,
    responses={400: {"model": ErrorResponse}},
)
async def start_test(
    body: TestRequest,
    settings: Settings = Depends(get_settings),
) -> TestResponse:
    """Queue a test run for a generated scraper script."""
    task = test_script_task.delay(
        project_name=body.project_name,
        domain=body.domain,
    )
    return TestResponse(task_id=task.id, status="queued")


@router.get(
    path="/result/{task_id}",
    response_model=TestResultResponse,
    responses={404: {"model": ErrorResponse}},
)
async def test_result(task_id: str) -> TestResultResponse:
    """Get the result of a test task."""
    result = test_script_task.AsyncResult(task_id)

    if result.state == "PENDING":
        return TestResultResponse(status="queued", success=False)

    if result.state == "PROGRESS":
        meta = result.info or {}
        return TestResultResponse(
            status="in_progress",
            success=False,
            fix_attempts=meta.get("fix_attempts"),
        )

    if result.state == "SUCCESS":
        data = result.result or {}
        return TestResultResponse(
            status="completed",
            success=data.get("success", False),
            output_sample=data.get("output_sample"),
            rows_extracted=data.get("rows_extracted"),
            issues=data.get("issues"),
            fix_attempts=data.get("fix_attempts"),
        )

    # FAILURE
    return TestResultResponse(
        status="failed",
        success=False,
        issues=[str(result.info)] if result.info else None,
    )