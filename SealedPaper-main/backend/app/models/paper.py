import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import PaperStatus


class GeneratedPaper(TimestampMixin, Base):
    """One paper. Papers produced by the same run share a generation_id."""

    __tablename__ = "generated_papers"
    __table_args__ = (UniqueConstraint("generation_id", "variant_code"),)

    paper_id: Mapped[uuid.UUID] = uuid_pk()
    generation_id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, index=True)
    exam_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exams.exam_id", ondelete="RESTRICT"), index=True
    )
    variant_code: Mapped[str] = mapped_column(String(32))
    generated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="RESTRICT"), index=True
    )
    content_hash: Mapped[str | None] = mapped_column(String(128), index=True)
    storage_ref: Mapped[str | None] = mapped_column(String(500))
    extra: Mapped[dict] = mapped_column("metadata", JSONB, default=dict, server_default="{}")
    status: Mapped[str] = status_column(PaperStatus, PaperStatus.PENDING)

    exam: Mapped["Exam"] = relationship(back_populates="papers")  # noqa: F821
    question_links: Mapped[list["PaperQuestion"]] = relationship(
        order_by="PaperQuestion.position", cascade="all, delete-orphan"
    )
    distributions: Mapped[list["PaperDistribution"]] = relationship(back_populates="paper", passive_deletes="all")  # noqa: F821

    @property
    def question_ids(self) -> list[uuid.UUID]:
        return [link.question_id for link in self.question_links]


class PaperQuestion(Base):
    __tablename__ = "paper_questions"
    __table_args__ = (
        UniqueConstraint("paper_id", "position"),
        CheckConstraint("position > 0", name="position_positive"),
    )

    paper_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generated_papers.paper_id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questions.question_id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    position: Mapped[int]
