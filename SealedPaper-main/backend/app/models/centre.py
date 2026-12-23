import uuid

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import RecordStatus


class ExaminationCentre(TimestampMixin, Base):
    __tablename__ = "examination_centres"
    __table_args__ = (CheckConstraint("capacity >= 0", name="capacity_non_negative"),)

    centre_id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(100), index=True)
    address: Mapped[str | None] = mapped_column(String(500))
    capacity: Mapped[int] = mapped_column(default=0, server_default="0")
    status: Mapped[str] = status_column(RecordStatus, RecordStatus.ACTIVE)

    users: Mapped[list["User"]] = relationship(back_populates="centre", passive_deletes="all")  # noqa: F821
    distributions: Mapped[list["PaperDistribution"]] = relationship(back_populates="centre", passive_deletes="all")  # noqa: F821
