"""API route aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.routes.capture import router as capture_router
from backend.api.routes.generate import router as generate_router
from backend.api.routes.test import router as test_router
from backend.api.routes.projects import router as projects_router

router = APIRouter()
router.include_router(capture_router)
router.include_router(generate_router)
router.include_router(test_router)
router.include_router(projects_router)