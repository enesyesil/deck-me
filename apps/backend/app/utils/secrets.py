"""macOS Keychain wrapper for API key storage."""

from __future__ import annotations

import keyring

SERVICE = "deck-me"


def get_api_key(provider: str) -> str | None:
    """Get API key from macOS Keychain. Returns None if not set."""
    return keyring.get_password(SERVICE, f"{provider}_api_key")


def set_api_key(provider: str, key: str) -> None:
    """Store API key in macOS Keychain."""
    if not key or len(key) < 10:
        raise ValueError("API key appears too short")
    keyring.set_password(SERVICE, f"{provider}_api_key", key)


def delete_api_key(provider: str) -> None:
    """Remove API key from macOS Keychain."""
    try:
        keyring.delete_password(SERVICE, f"{provider}_api_key")
    except keyring.errors.PasswordDeleteError:
        pass  # Already deleted
