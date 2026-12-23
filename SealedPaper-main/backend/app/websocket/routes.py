import json

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect

from app.api.deps import websocket_access_guard
from app.core.config import get_settings
from app.websocket.events import Channel
from app.websocket.manager import manager

router = APIRouter()


@router.websocket("/ws/events", dependencies=[Depends(websocket_access_guard)])
async def events_socket(websocket: WebSocket, channels: str | None = Query(None)):
    # CORS does not apply to WebSockets, so browser origins are checked here.
    origin = websocket.headers.get("origin")
    if origin and origin.rstrip("/") not in get_settings().cors_origins:
        await websocket.close(code=1008)
        return
    try:
        selected = {Channel(c.strip()) for c in channels.split(",")} if channels else set(Channel)
    except ValueError:
        await websocket.close(code=1008)
        return

    connection = await manager.connect(websocket, selected, get_settings().ws_queue_size)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            try:
                payload = json.loads(message.get("text") or "")
            except ValueError:
                payload = None
            if isinstance(payload, dict) and payload.get("type") == "ping":
                manager.send(connection, {"type": "pong"})
            else:
                manager.send(connection, {"type": "error", "code": "UNSUPPORTED_MESSAGE"})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await manager.disconnect(connection)
