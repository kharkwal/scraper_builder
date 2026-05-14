"""Project management endpoints."""

from __future__ import annotations

import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_settings
from backend.api.schemas import (
    ErrorResponse,
    ProjectDetailResponse,
    ProjectListResponse,
)
from backend.config.paths import get_project_dir
from backend.config.settings import Settings
from backend.utils.io import read_json

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get(path="", response_model=ProjectListResponse)
async def list_projects(
    settings: Settings = Depends(get_settings),
) -> ProjectListResponse:
    """Return a list of all project names."""
    projects_dir = Path(settings.projects_dir)
    if not projects_dir.exists():
        return ProjectListResponse(projects=[])

    projects = sorted(
        d.name
        for d in projects_dir.iterdir()
        if d.is_dir() and not d.name.startswith(".")
    )
    return ProjectListResponse(projects=projects)


@router.get(
    path="/{name}",
    response_model=ProjectDetailResponse,
    responses={404: {"model": ErrorResponse}},
)
async def project_detail(
    name: str,
    settings: Settings = Depends(get_settings),
) -> ProjectDetailResponse:
    """Return details about a specific project."""
    project_dir = get_project_dir(name, base_dir=settings.projects_dir)
    if not project_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{name}' not found",
        )

    # Discover domains (sub-directories)
    domains = sorted(
        d.name
        for d in project_dir.iterdir()
        if d.is_dir() and not d.name.startswith(".")
    )

    # List all files recursively (relative paths)
    files = sorted(
        str(f.relative_to(project_dir))
        for f in project_dir.rglob("*")
        if f.is_file()
    )

    # Creation time
    stat = project_dir.stat()
    created_at = datetime.datetime.fromtimestamp(
        stat.st_ctime, tz=datetime.timezone.utc
    ).isoformat()

    return ProjectDetailResponse(
        name=name,
        domains=domains,
        files=files,
        created_at=created_at,
    )


@router.get(
    path="/{name}/sample-data",
    responses={404: {"model": ErrorResponse}},
)
async def sample_data(
    name: str,
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return sample extracted data for a project (first domain found)."""
    project_dir = get_project_dir(name, base_dir=settings.projects_dir)
    if not project_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{name}' not found",
        )

    # Look for any sample_output.json under the project
    for sample_file in project_dir.rglob("sample_output.json"):
        data = read_json(sample_file)
        return {"project": name, "file": str(sample_file.name), "data": data}

    return {"project": name, "file": None, "data": None}