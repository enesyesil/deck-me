"""WebSocket progress manager."""

from __future__ import annotations

import json
import structlog
from fastapi import WebSocket, WebSocketDisconnect

logger = structlog.get_logger()


class ProgressManager:
    """Manages WebSocket connections and broadcasts progress updates."""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.append(ws)
        logger.info("ws_connected", total=len(self._connections))

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self._connections:
            self._connections.remove(ws)
        logger.info("ws_disconnected", total=len(self._connections))

    async def broadcast(self, event_type: str, payload: dict) -> None:  # type: ignore[type-arg]
        """Broadcast a message to all connected clients."""
        message = json.dumps({"type": event_type, **payload})
        dead: list[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


# Singleton instance
progress_manager = ProgressManager()
