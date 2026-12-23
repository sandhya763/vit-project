"""Publishes sample events without touching the database (ENABLE_DEMO_ENDPOINTS=true only)."""

from uuid import uuid4

from fastapi import APIRouter
from pydantic import Field

from app.schemas.common import ApiResponse, InputModel
from app.services.publisher import publish_event
from app.websocket.events import EventMessage, EventType

router = APIRouter(prefix="/demo", tags=["Demo"])

SAMPLES = {
    EventType.SECURITY_EVENT_CREATED: lambda: {"event_id": str(uuid4()), "severity": "high"},
    EventType.SECURITY_EVENT_UPDATED: lambda: {"event_id": str(uuid4()), "status": "resolved"},
    EventType.GENERATION_STATUS: lambda: {
        "generation_id": str(uuid4()), "paper_id": str(uuid4()), "status": "generating"},
    EventType.DISTRIBUTION_STATUS: lambda: {
        "distribution_id": str(uuid4()), "status": "in_transit"},
    EventType.CENTRE_STATUS: lambda: {"centre_id": str(uuid4()), "status": "active"},
}


class DemoEvent(InputModel):
    type: EventType = EventType.SECURITY_EVENT_CREATED
    data: dict | None = Field(None, max_length=20)


@router.post("/publish", status_code=202, response_model=ApiResponse[EventMessage])
def publish_demo(body: DemoEvent):
    data = body.data if body.data is not None else SAMPLES[body.type]()
    return ApiResponse[EventMessage](data=publish_event(body.type, {**data, "demo": True}))
