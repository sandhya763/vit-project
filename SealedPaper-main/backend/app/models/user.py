import uuid

from sqlalchemy import ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, status_column, uuid_pk
from app.models.enums import RecordStatus


class Role(TimestampMixin, Base):
    __tablename__ = "roles"

    role_id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(64), unique=True)
    description: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = status_column(RecordStatus, RecordStatus.ACTIVE)

    users: Mapped[list["User"]] = relationship(back_populates="role", passive_deletes="all")


class User(TimestampMixin, Base):
    """Identity record only. Credentials belong to the authentication module."""

    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = uuid_pk()
    username: Mapped[str] = mapped_column(String(64))
    email: Mapped[str] = mapped_column(String(254))
    full_name: Mapped[str] = mapped_column(String(200))
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.role_id", ondelete="RESTRICT"), index=True
    )
    centre_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("examination_centres.centre_id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = status_column(RecordStatus, RecordStatus.ACTIVE)

    role: Mapped[Role] = relationship(back_populates="users")
    centre: Mapped["ExaminationCentre | None"] = relationship(back_populates="users")  # noqa: F821


Index("uq_users_username_lower", func.lower(User.username), unique=True)
Index("uq_users_email_lower", func.lower(User.email), unique=True)
