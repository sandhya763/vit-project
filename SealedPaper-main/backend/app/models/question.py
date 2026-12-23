import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import QuestionStatus, RecordStatus


class QuestionBank(TimestampMixin, Base):
    __tablename__ = "question_banks"

    question_bank_id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), unique=True)
    subject: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str | None] = mapped_column(String(500))
    exam_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("exams.exam_id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = status_column(RecordStatus, RecordStatus.ACTIVE)

    exam: Mapped["Exam | None"] = relationship(back_populates="question_banks")  # noqa: F821
    questions: Mapped[list["Question"]] = relationship(back_populates="question_bank", passive_deletes="all")


class Question(TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint("marks > 0", name="marks_positive"),
        Index("ix_questions_bank_status", "question_bank_id", "status"),
    )

    question_id: Mapped[uuid.UUID] = uuid_pk()
    question_bank_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("question_banks.question_bank_id", ondelete="RESTRICT"), index=True
    )
    content: Mapped[str] = mapped_column(Text)  # may hold ciphertext from the encryption module
    marks: Mapped[int] = mapped_column(default=1, server_default="1")
    difficulty: Mapped[str | None] = mapped_column(String(32), index=True)
    extra: Mapped[dict] = mapped_column("metadata", JSONB, default=dict, server_default="{}")
    status: Mapped[str] = status_column(QuestionStatus, QuestionStatus.DRAFT)

    question_bank: Mapped[QuestionBank] = relationship(back_populates="questions")
