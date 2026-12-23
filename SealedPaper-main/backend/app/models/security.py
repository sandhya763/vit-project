import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import SecurityEventStatus, Severity


def _ref(target: str) -> Mapped[uuid.UUID | None]:
    return mapped_column(ForeignKey(target, ondelete="RESTRICT"), index=True)


class SecurityEvent(TimestampMixin, Base):
    __tablename__ = "security_events"
    __table_args__ = (Index("ix_security_events_occurred_at", "occurred_at"),)

    event_id: Mapped[uuid.UUID] = uuid_pk()
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    severity: Mapped[str] = status_column(Severity, Severity.INFO)
    status: Mapped[str] = status_column(SecurityEventStatus, SecurityEventStatus.OPEN)
    source: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(1000))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_id: Mapped[uuid.UUID | None] = _ref("users.user_id")
    centre_id: Mapped[uuid.UUID | None] = _ref("examination_centres.centre_id")
    exam_id: Mapped[uuid.UUID | None] = _ref("exams.exam_id")
    paper_id: Mapped[uuid.UUID | None] = _ref("generated_papers.paper_id")
    distribution_id: Mapped[uuid.UUID | None] = _ref("paper_distributions.distribution_id")
    details: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
