"""WebSocket connection manager for live updates."""

import json
import logging
import threading
from collections import defaultdict

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for real-time updates.

    Thread-safe: background threads may trigger broadcasts via
    asyncio.run_coroutine_threadsafe while the event loop mutates
    connection lists concurrently.
    """

    def __init__(self):
        self._lock = threading.Lock()
        # General notification connections
        self._connections: list[WebSocket] = []
        # The user each general connection belongs to (`send_to_user`)
        self._user_of: dict[WebSocket, int | None] = {}
        # Run-specific connections (run_id -> list of websockets)
        self._run_connections: dict[int, list[WebSocket]] = defaultdict(list)

    async def connect(self, websocket: WebSocket, user_id: int | None = None) -> None:
        """Accept a general notification connection, of `user_id`."""
        await websocket.accept()
        with self._lock:
            self._connections.append(websocket)
            self._user_of[websocket] = user_id
            count = len(self._connections)
        logger.debug(f"WebSocket connected. Total: {count}")

    async def connect_to_run(self, websocket: WebSocket, run_id: int) -> None:
        """Accept a run-specific connection for live output."""
        await websocket.accept()
        with self._lock:
            self._run_connections[run_id].append(websocket)
        logger.debug(f"WebSocket connected to run {run_id}")

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a general connection."""
        with self._lock:
            self._user_of.pop(websocket, None)
            if websocket in self._connections:
                self._connections.remove(websocket)
                logger.debug(f"WebSocket disconnected. Total: {len(self._connections)}")

    def disconnect_from_run(self, websocket: WebSocket, run_id: int) -> None:
        """Remove a run-specific connection."""
        with self._lock:
            if run_id in self._run_connections:
                conns = self._run_connections[run_id]
                if websocket in conns:
                    conns.remove(websocket)
                if not conns:
                    del self._run_connections[run_id]

    async def broadcast(self, message: dict, user_id: int | None = None) -> None:
        """Send a message to all general connections, or to `user_id`'s only."""
        data = json.dumps(message)
        with self._lock:
            snapshot = [
                ws for ws in self._connections if user_id is None or self._user_of[ws] == user_id
            ]
        disconnected: list[WebSocket] = []
        for ws in snapshot:
            try:
                await ws.send_text(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.disconnect(ws)

    async def send_to_run(self, run_id: int, message: dict) -> None:
        """Send a message to all connections watching a specific run."""
        with self._lock:
            if run_id not in self._run_connections:
                return
            snapshot = list(self._run_connections[run_id])

        data = json.dumps(message)
        disconnected: list[WebSocket] = []
        for ws in snapshot:
            try:
                await ws.send_text(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.disconnect_from_run(ws, run_id)

    async def broadcast_package_status(
        self, env_id: int, package_name: str, status: str, **extra
    ) -> None:
        """Broadcast a package install status change to all listeners."""
        await self.broadcast(
            {
                "type": "package_status_changed",
                "environment_id": env_id,
                "package_name": package_name,
                "status": status,
                **extra,
            }
        )

    async def broadcast_run_status(self, run_id: int, status: str, **extra) -> None:
        """Broadcast a run status change to both run-watchers and general listeners."""
        message = {
            "type": "run_status_changed",
            "run_id": run_id,
            "status": status,
            **extra,
        }
        await self.send_to_run(run_id, message)
        await self.broadcast(message)

    async def send_run_output(self, run_id: int, line: str) -> None:
        """Send a line of live output to run watchers."""
        await self.send_to_run(
            run_id,
            {
                "type": "run_output",
                "run_id": run_id,
                "line": line,
            },
        )

    async def broadcast_docker_build_log(
        self,
        env_id: int,
        line: str,
        done: bool = False,
    ) -> None:
        """Broadcast a Docker build log line to all listeners."""
        await self.broadcast(
            {
                "type": "docker_build_log",
                "environment_id": env_id,
                "line": line,
                "done": done,
            }
        )

    async def broadcast_notification(self, title: str, message: str, level: str = "info") -> None:
        """Broadcast a notification to all connections."""
        await self.broadcast(
            {
                "type": "notification",
                "title": title,
                "message": message,
                "level": level,
            }
        )

    async def broadcast_recording_status(self, recording_id: int, status: str, **extra) -> None:
        """Broadcast a recording session status change to all listeners."""
        await self.broadcast(
            {
                "type": "recording_status_changed",
                "recording_id": recording_id,
                "status": status,
                **extra,
            }
        )

    async def broadcast_recording_event(self, recording_id: int, event_data: dict) -> None:
        """Broadcast a captured recording event to all listeners."""
        await self.broadcast(
            {
                "type": "recording_event",
                "recording_id": recording_id,
                "event": event_data,
            }
        )

    @property
    def connection_count(self) -> int:
        # M1: take the lock — reading/iterating the connection collections
        # while the event loop mutates them from another thread can raise
        # "dictionary/list changed size during iteration".
        with self._lock:
            return len(self._connections)

    @property
    def run_connection_count(self) -> int:
        with self._lock:
            return sum(len(conns) for conns in self._run_connections.values())


# Singleton manager
ws_manager = ConnectionManager()
