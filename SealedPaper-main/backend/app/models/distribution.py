import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import DistributionStatus


class PaperDistribution(TimestampMixin, Base):
    __tablename__ = "paper_distributions"
    __table_args__ = (UniqueConstraint("paper_id", "centre_id"),)

    distribution_id: Mapped[uuid.UUID] = uuid_pk()
    paper_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generated_papers.paper_id", ondelete="RESTRICT"), index=True
    )
    centre_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("examination_centres.centre_id", ondelete="RESTRICT"), index=True
    )
    distributed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="RESTRICT"), index=True
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = status_column(DistributionStatus, DistributionStatus.PENDING)

    paper: Mapped["GeneratedPaper"] = relationship(back_populates="distributions")  # noqa: F821
    centre: Mapped["ExaminationCentre"] = relationship(back_populates="distributions")  # noqa: F821
