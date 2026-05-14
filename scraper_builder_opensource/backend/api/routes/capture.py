"""Recording / capture endpoints."""
from __future__ import annotations

"""
Actual Puppeteer recording runs in the frontend Node.js server.
These endpoints manage project state on the backend side.
"""

import uuid
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_settings
from backend.api.schemas import (
    CaptureStartRequest,
    CaptureStartResponse,
    CaptureStopRequest,
    CaptureStopResponse,
    ErrorResponse,
)
from backend.config.paths import ensure_project_dir, get_domain_file
from backend.config.settings import Settings
from backend.utils.io import read_json, write_json

router = APIRouter(prefix="/api/capture", tags=["capture"])

# In-memory session store (process-scoped)
_sessions: Dict[str, dict] = {}

@router.post(
    path="/start",
    response_model=CaptureStartResponse,
    responses={400: {"model": ErrorResponse}},
)
async def start_capture(
    body: CaptureStartRequest,
    settings: Settings = Depends(get_settings),
) -> CaptureStartResponse:
    """Start a new recording session and prepare the project directory."""
    session_id = uuid.uuid4().hex
    project_dir = ensure_project_dir(body.project_name, base_dir=settings.projects_dir)

    _sessions[session_id] = {
        "project_name": body.project_name,
        "url": str(body.url),
        "project_dir": str(project_dir),
        "status": "recording",
    }

    return CaptureStartResponse(session_id=session_id, status="recording")

@router.post(
    path="/stop",
    response_model=CaptureStopResponse,
    responses={404: {"model": ErrorResponse}},
)
async def stop_capture(
    body: CaptureStopRequest,
    settings: Settings = Depends(get_settings),
) -> CaptureStopResponse:
    """Stop an active recording session and persist captured data."""
    session = _sessions.pop(body.session_id, None)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {body.session_id} not found",
        )

    project_name = session["project_name"]
    url = session["url"]

    # Derive domain from the recorded URL
    from urllib.parse import urlparse

    domain = urlparse(url).netloc.replace("www.", "")

    actions_path = get_domain_file(project_name, domain, "actions.json", base_dir=settings.projects_dir)
    network_path = get_domain_file(project_name, domain, "network_logs.json", base_dir=settings.projects_dir)

    # Files are written by the frontend Node server; verify they exist or
    # initialise empty placeholders so the response paths are always valid.
    if not actions_path.exists():
        write_json(actions_path, [])
    if not network_path.exists():
        write_json(network_path, [])

    actions = read_json(actions_path)
    screenshots_dir = actions_path.parent / "screenshots"
    screenshots_count = len(list(screenshots_dir.glob("*.png"))) if screenshots_dir.exists() else 0

    return CaptureStopResponse(
        status="stopped",
        actions_file=str(actions_path),
        network_logs_file=str(network_path),
        screenshots_count=screenshots_count,
    )

@router.get(
    path="/status/{session_id}",
    responses={404: {"model": ErrorResponse}},
)
async def capture_status(session_id: str) -> dict:
    """Return the current status of a recording session."""
    session = _sessions.get(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found",
        )
    
    return {"session_id": session_id, "status": session["status"]}