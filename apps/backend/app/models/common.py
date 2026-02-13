"""Shared API response models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ApiError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ApiResponse(BaseModel):
    ok: bool
    data: Any | None = None
    error: ApiError | None = None
    meta: dict[str, Any] | None = None


def success(data: Any = None, *, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a successful API response dict."""
    resp: dict[str, Any] = {"ok": True, "data": data}
    if meta:
        resp["meta"] = meta
    return resp


def error(
    code: str,
    message: str,
    *,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build an error API response dict."""
    err: dict[str, Any] = {"code": code, "message": message}
    if details:
        err["details"] = details
    return {"ok": False, "error": err}
