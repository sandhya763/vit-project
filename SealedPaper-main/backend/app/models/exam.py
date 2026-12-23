import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import ExamStatus


class Exam(TimestampMixin, Base):
    __tablename__ = "exams"
    __table_args__ = (CheckConstraint("duration_minutes > 0", name="duration_positive"),)

    exam_id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(32), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(100), index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    duration_minutes: Mapped[int]
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = status_column(ExamStatus, ExamStatus.DRAFT)

    question_banks: Mapped[list["QuestionBank"]] = relationship(back_populates="exam", passive_deletes="all")  # noqa: F821
    papers: Mapped[list["GeneratedPaper"]] = relationship(back_populates="exam", passive_deletes="all")  # noqa: F821
