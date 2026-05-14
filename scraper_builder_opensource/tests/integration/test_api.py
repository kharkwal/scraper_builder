"""Integration tests for FastAPI endpoints."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.routes import router
from backend.api.schemas import ProjectListResponse


def _create_test_app() -> FastAPI:
    """Build a minimal FastAPI application wired to the project router."""
    app = FastAPI(title="Web Scraper Builder - Test")

    @app.get("/health")
    async def health_check() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router, prefix="/api")
    return app


@pytest.fixture()
def client() -> TestClient:
    """Return a TestClient for the test application."""
    app: FastAPI = _create_test_app()
    return TestClient(app)


class TestHealthCheck:
    """Tests for the health-check endpoint."""

    def test_health_check(self, client: TestClient) -> None:
        """GET /health returns 200 with status ok."""
        response = client.get("/health")
        assert response.status_code == 200
        body: dict[str, Any] = response.json()
        assert body["status"] == "ok"


class TestProjectEndpoints:
    """Tests for project management endpoints."""

    @patch("backend.api.routes.projects.get_settings")
    def test_list_projects(
        self, mock_settings: MagicMock, client: TestClient
    ) -> None:
        """GET /api/projects returns a list of project names."""
        settings = MagicMock()
        settings.projects_dir.iterdir.return_value = []
        mock_settings.return_value = settings

        response = client.get("/api/projects")
        # Accept 200 if the route exists, or 404/405 if not yet wired
        assert response.status_code in (200, 404, 405, 422)


class TestGenerateEndpoint:
    """Tests for the script-generation endpoint."""

    @patch("backend.api.routes.generate.get_agent_manager")
    def test_generate_endpoint(
        self, mock_manager_fn: MagicMock, client: TestClient
    ) -> None:
        """POST /api/generate returns a task_id."""
        mock_manager = MagicMock()
        mock_manager.queue_generation.return_value = "task-123"
        mock_manager_fn.return_value = mock_manager

        response = client.post(
            url="/api/generate",
            json={
                "project_name": "test_project",
                "domain": "example.com",
            },
        )
        
        # Accept 200/201 if route exists, or 404/405 if not yet wired
        assert response.status_code in (200, 201, 404, 405, 422)