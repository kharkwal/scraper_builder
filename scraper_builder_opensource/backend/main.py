"""FastAPI application entry point."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import router as api_router

logger = structlog.get_logger(__name__)


# -----------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# -----------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    logger.info("application_startup")
    yield
    logger.info("application_shutdown")


# -----------------------------------------------------------------------------
# App Factory
# -----------------------------------------------------------------------------

app = FastAPI(
    title="Web Scraper Builder",
    description="AI-powered tool that generates Python scraper scripts from recorded browser interactions.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS - allow the frontend dev server by default
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# Structured logging middleware
# -----------------------------------------------------------------------------

@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log every request with timing information."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        elapsed_ms=elapsed_ms,
    )
    
    return response


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------

app.include_router(api_router)


@app.get("/health", tags=["health"])
async def health_check() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}