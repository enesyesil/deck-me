"""Settings routes — API key management and theme listing."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.models.common import success, error
from app.planner.theme_loader import list_themes
from app.providers.registry import list_providers
from app.utils.secrets import get_api_key, set_api_key, delete_api_key

router = APIRouter(prefix="/settings", tags=["settings"])


class ApiKeyRequest(BaseModel):
    provider: str
    key: str


@router.get("/providers")
async def get_providers() -> dict:  # type: ignore[type-arg]
    """List available and configured providers."""
    available = list_providers()
    all_providers = ["openai", "anthropic", "google"]
    return success({
        "available": available,
        "all": [
            {"id": p, "configured": p in available}
            for p in all_providers
        ],
    })


@router.post("/api-keys")
async def save_api_key(request: ApiKeyRequest) -> dict:  # type: ignore[type-arg]
    """Store an API key in the macOS Keychain."""
    try:
        set_api_key(request.provider, request.key)
        # Re-discover providers so newly-saved keys are picked up immediately
        from app.providers.registry import init_providers
        init_providers()
        return success({"provider": request.provider, "saved": True})
    except ValueError as e:
        return error("INVALID_KEY", str(e))


@router.delete("/api-keys/{provider}")
async def remove_api_key(provider: str) -> dict:  # type: ignore[type-arg]
    """Remove an API key from the Keychain."""
    delete_api_key(provider)
    return success({"provider": provider, "deleted": True})


@router.get("/api-keys/{provider}/status")
async def check_api_key(provider: str) -> dict:  # type: ignore[type-arg]
    """Check if an API key is configured (doesn't reveal the key)."""
    key = get_api_key(provider)
    return success({
        "provider": provider,
        "configured": key is not None and len(key) > 10,
    })


@router.get("/themes")
async def get_themes() -> dict:  # type: ignore[type-arg]
    """List all available presentation themes."""
    return success(list_themes())
