"""Shared dependencies and the integration points for the authentication module.

No authentication happens here. The auth module replaces these three functions
through `app.dependency_overrides` (see README, "Adding a module").
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Query, WebSocket
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.db.session import get_db


def access_guard(request: Request) -> None:
    """Runs before every /api/v1 route. Allows everything until overridden."""


def websocket_access_guard(websocket: WebSocket) -> None:
    """Runs before a WebSocket is accepted. Allows everything until overridden."""


def get_current_actor_id() -> UUID | None:
    """user_id written to audit logs. Never taken from an unverified header."""
    return None


DbSession = Annotated[Session, Depends(get_db)]
ActorId = Annotated[UUID | None, Depends(get_current_actor_id)]


class Pagination:
    def __init__(
        self,
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0, le=1_000_000),
    ):
        self.limit = limit
        self.offset = offset


Page = Annotated[Pagination, Depends()]
