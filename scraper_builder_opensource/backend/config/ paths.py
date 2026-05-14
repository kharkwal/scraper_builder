"""Centralized path resolution for the project."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = BASE_DIR / "backend"
TEMPLATES_DIR = BACKEND_DIR / "templates"
PROJECTS_DIR = BASE_DIR / "projects"
OUTPUT_DIR = BASE_DIR / "output"


def get_project_dir(project_name: str) -> Path:
    """Return the directory for a given project."""
    return PROJECTS_DIR / project_name


def get_domain_file(project_name: str, domain: str, suffix: str) -> Path:
    """Return a domain-specific file path within a project."""
    return get_project_dir(project_name) / f"{domain}_{suffix}"


def ensure_project_dir(project_name: str) -> Path:
    """Create the project directory if it doesn't exist and return it."""
    project_dir = get_project_dir(project_name)
    project_dir.mkdir(parents=True, exist_ok=True)
    return project_dir