import time
from uuid import uuid4

import pytest
from starlette.websockets import WebSocketDisconnect

from app.websocket.manager import manager
from tests.conftest import API


def connect(client, query=""):
    socket = client.websocket_connect(f"/ws/events{query}")
    return socket


def wait_for_count(expected):
    deadline = time.time() + 2
    while manager.count != expected and time.time() < deadline:
        time.sleep(0.01)
    assert manager.count == expected


def test_connect_ping_and_bad_message(client):
    with connect(client) as ws:
        ready = ws.receive_json()
        assert ready["type"] == "connection.ready" and len(ready["channels"]) == 4
        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}
        ws.send_text("not json")
        assert ws.receive_json()["code"] == "UNSUPPORTED_MESSAGE"
    wait_for_count(0)


@pytest.mark.parametrize("event_type", [
    "security.event.created", "generation.status.changed",
    "distribution.status.changed", "centre.status.changed",
])
def test_broadcast_to_multiple_clients(client, event_type):
    with connect(client) as first, connect(client) as second:
        first.receive_json(), second.receive_json()
        response = client.post(f"{API}/demo/publish", json={"type": event_type})
        assert response.status_code == 202
        a, b = first.receive_json(), second.receive_json()
        assert a == b and a["type"] == event_type and a["version"] == "1.0"
        assert a["data"]["demo"] is True


def test_channel_filter_and_disconnect(client):
    with connect(client, "?channels=centre") as centre_only:
        centre_only.receive_json()
        with connect(client) as other:
            other.receive_json()
            wait_for_count(2)
        wait_for_count(1)
        client.post(f"{API}/demo/publish", json={"type": "security.event.created"})
        client.post(f"{API}/demo/publish", json={"type": "centre.status.changed"})
        assert centre_only.receive_json()["channel"] == "centre"


def test_database_changes_publish_events(client, make):
    with connect(client) as ws:
        ws.receive_json()
        centre = make("centres", code="WS", name="W", city="Chennai")
        assert ws.receive_json()["data"]["centre_id"] == centre["centre_id"]
        exam = make("exams", code="E", title="T", subject="S", duration_minutes=60)
        paper = make("papers", exam_id=exam["exam_id"], variant_code="A")
        generated = ws.receive_json()
        assert generated["type"] == "generation.status.changed"
        assert generated["data"]["generation_id"] == paper["generation_id"]
        dist = make("distributions", paper_id=paper["paper_id"], centre_id=centre["centre_id"])
        assert ws.receive_json()["data"]["distribution_id"] == dist["distribution_id"]
        event = make("security-events", event_type="a.b", source="t", description="d",
                     details={"private": "value"})
        message = ws.receive_json()
        assert message["data"]["event_id"] == event["event_id"]
        assert "details" not in message["data"]


@pytest.mark.parametrize("query,headers", [
    ("?channels=bogus", {}),
    ("", {"origin": "http://evil.test"}),
])
def test_rejected_connections(client, query, headers):
    with pytest.raises(WebSocketDisconnect) as info:
        with client.websocket_connect(f"/ws/events{query}", headers=headers) as ws:
            ws.receive_json()
    assert info.value.code == 1008


def test_allowed_origin(client):
    headers = {"origin": "http://localhost:5173"}
    with client.websocket_connect("/ws/events", headers=headers) as ws:
        assert ws.receive_json()["type"] == "connection.ready"


def test_slow_client_is_dropped():
    import asyncio

    from app.services.publisher import publish_event
    from app.websocket.events import Channel, EventType

    class Stuck:
        closed = None

        async def accept(self):
            pass

        async def send_text(self, text):
            await asyncio.Event().wait()

        async def close(self, code):
            self.closed = code

    async def scenario():
        socket = Stuck()
        connection = await manager.connect(socket, set(Channel), queue_size=2)
        for _ in range(5):
            publish_event(EventType.CENTRE_STATUS, {"centre_id": str(uuid4())})
        await asyncio.sleep(0.05)
        assert connection not in manager._connections
        assert socket.closed == 1013

    asyncio.run(scenario())
