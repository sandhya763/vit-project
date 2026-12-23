"""WebSocket message structure (stable contract)."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.utils.time import utcnow


class Channel(StrEnum):
    SECURITY = "security"
    GENERATION = "generation"
    DISTRIBUTION = "distribution"
    CENTRE = "centre"


class EventType(StrEnum):
    SECURITY_EVENT_CREATED = "security.event.created"
    SECURITY_EVENT_UPDATED = "security.event.updated"
    GENERATION_STATUS = "generation.status.changed"
    DISTRIBUTION_STATUS = "distribution.status.changed"
    CENTRE_STATUS = "centre.status.changed"


CHANNEL_OF = {
    EventType.SECURITY_EVENT_CREATED: Channel.SECURITY,
    EventType.SECURITY_EVENT_UPDATED: Channel.SECURITY,
    EventType.GENERATION_STATUS: Channel.GENERATION,
    EventType.DISTRIBUTION_STATUS: Channel.DISTRIBUTION,
    EventType.CENTRE_STATUS: Channel.CENTRE,
}


class EventMessage(BaseModel):
    message_id: UUID = Field(default_factory=uuid4)
    version: str = "1.0"
    type: EventType
    channel: Channel
    occurred_at: datetime = Field(default_factory=utcnow)
    data: dict
