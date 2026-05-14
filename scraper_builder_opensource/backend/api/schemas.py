"""Pydantic models for API request and response payloads."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, HttpUrl


# --------------------------------------------------------------------------
# Capture (recording) endpoints
# --------------------------------------------------------------------------


class CaptureStartRequest(BaseModel):
    """Request to start a browser recording session."""

    url: HttpUrl
    project_name: str


class CaptureStartResponse(BaseModel):
    """Response after starting a recording session."""

    session_id: str
    status: str


class CaptureStopRequest(BaseModel):
    """Request to stop an active recording session."""

    session_id: str


class CaptureStopResponse(BaseModel):
    """Response after stopping a recording session."""

    status: str
    actions_file: str
    network_logs_file: str
    screenshots_count: int


# --------------------------------------------------------------------------
# Script generation endpoints
# --------------------------------------------------------------------------


class GenerateRequest(BaseModel):
    """Request to generate a scraper script."""

    project_name: str
    domain: str
    skip_testing: bool = False


class GenerateResponse(BaseModel):
    """Response after queuing script generation."""

    task_id: str
    status: str


class ProgressResponse(BaseModel):
    """Polling response for long-running tasks."""

    status: Literal["queued", "in_progress", "completed", "failed"]
    stage: str | None = None
    progress_percent: float | None = None
    message: str | None = None
    result: dict | None = None


# --------------------------------------------------------------------------
# Testing endpoints
# --------------------------------------------------------------------------


class TestRequest(BaseModel):
    """Request to test a generated scraper script."""

    project_name: str
    domain: str


class TestResponse(BaseModel):
    """Response after queuing a test run."""

    task_id: str
    status: str


class TestResultResponse(BaseModel):
    """Result of a completed test run."""

    status: str
    success: bool
    output_sample: str | None = None
    rows_extracted: int | None = None
    issues: list[str] | None = None
    fix_attempts: int | None = None


# --------------------------------------------------------------------------
# Project management endpoints
# --------------------------------------------------------------------------


class ProjectListResponse(BaseModel):
    """List of all available projects."""

    projects: list[str]


class ProjectDetailResponse(BaseModel):
    """Detailed information about a single project."""

    name: str
    domains: list[str]
    files: list[str]
    created_at: str | None = None


# --------------------------------------------------------------------------
# Common
# --------------------------------------------------------------------------


class ErrorResponse(BaseModel):
    """Standard error payload."""

    detail: str