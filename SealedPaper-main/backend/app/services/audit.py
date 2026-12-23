"""Audit logging. Call inside the same transaction as the change being recorded."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AuditLog
from app.utils.context import get_request_id


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: UUID | None,
    actor_user_id: UUID | None = None,
    details: dict | None = None,
) -> AuditLog:
    """Add an audit row without committing. Never put secrets or question text in details."""
    entry = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=actor_user_id,
        request_id=get_request_id(),
        details=details or {},
    )
    db.add(entry)
    return entry
