"""In-memory connection manager.

Each client has its own bounded queue and sender task, so a slow client cannot
delay the others. State is per process: run a single worker, or replace `publish`
with a broker-backed fan-out (for example Redis pub/sub) before scaling out.
"""

import asyncio
import json
import logging
from contextlib import suppress

from fastapi import WebSocket

from app.websocket.events import Channel, EventMessage

logger = logging.getLogger("sealedpaper.websocket")


class Connection:
    def __init__(self, websocket: WebSocket, channels: set[Channel], queue_size: int):
        self.websocket = websocket
        self.channels = channels
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=queue_size)
        self.loop = asyncio.get_running_loop()
        self.sender: asyncio.Task | None = None


class ConnectionManager:
    def __init__(self):
        self._connections: set[Connection] = set()

    @property
    def count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket, channels: set[Channel], queue_size: int) -> Connection:
        await websocket.accept()
        connection = Connection(websocket, channels, queue_size)
        connection.sender = asyncio.create_task(self._send_loop(connection))
        # Queued before registration so it is always the first message.
        self.send(connection, {"type": "connection.ready", "channels": sorted(channels)})
        self._connections.add(connection)
        return connection

    async def disconnect(self, connection: Connection) -> None:
        self._connections.discard(connection)
        if connection.sender and connection.sender is not asyncio.current_task():
            connection.sender.cancel()
            with suppress(asyncio.CancelledError):
                await connection.sender

    def send(self, connection: Connection, payload: dict) -> None:
        self._enqueue(connection, json.dumps(payload))

    def publish(self, message: EventMessage) -> None:
        """Broadcast to subscribers. Safe to call from any thread."""
        text = message.model_dump_json()
        for connection in list(self._connections):
            if message.channel in connection.channels:
                # RuntimeError: that client's event loop has already closed.
                with suppress(RuntimeError):
                    connection.loop.call_soon_threadsafe(self._enqueue, connection, text)

    def _enqueue(self, connection: Connection, text: str) -> None:
        try:
            connection.queue.put_nowait(text)
        except asyncio.QueueFull:
            logger.warning("Dropping slow WebSocket client")
            self._connections.discard(connection)
            if connection.sender:
                connection.sender.cancel()
            connection.loop.create_task(self._close(connection, 1013))

    async def _close(self, connection: Connection, code: int) -> None:
        with suppress(Exception):
            await connection.websocket.close(code=code)

    async def _send_loop(self, connection: Connection) -> None:
        try:
            while True:
                await connection.websocket.send_text(await connection.queue.get())
        except asyncio.CancelledError:
            raise
        except Exception:
            self._connections.discard(connection)


manager = ConnectionManager()
