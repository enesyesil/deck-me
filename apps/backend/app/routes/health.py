"""Health check route."""

from __future__ import annotations

from fastapi import APIRouter

from app.models.common import success

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:  # type: ignore[type-arg]
    return success({"status": "healthy", "version": "0.1.0"})
