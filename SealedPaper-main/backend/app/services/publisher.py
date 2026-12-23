"""The single entry point for publishing real-time events."""

from app.websocket.events import CHANNEL_OF, EventMessage, EventType
from app.websocket.manager import manager


def publish_event(event_type: EventType, data: dict) -> EventMessage:
    message = EventMessage(type=event_type, channel=CHANNEL_OF[event_type], data=data)
    manager.publish(message)
    return message
