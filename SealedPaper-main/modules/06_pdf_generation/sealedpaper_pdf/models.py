import datetime as dt

from sqlalchemy import DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "pdf_documents"
    __table_args__ = (
        UniqueConstraint("institution_id", "paper_id", "variant_id", "kind", "document_version",
                         name="uq_pdf_document_version"),
        Index("ix_pdf_documents_paper", "institution_id", "paper_id"),
    )

    document_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    institution_id: Mapped[str] = mapped_column(String(100))
    paper_id: Mapped[str] = mapped_column(String(100))
    generation_id: Mapped[str] = mapped_column(String(100))
    exam_id: Mapped[str] = mapped_column(String(100))
    question_bank_id: Mapped[str] = mapped_column(String(100))
    variant_id: Mapped[str] = mapped_column(String(100))
    document_hash: Mapped[str] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64))
    proof_manifest_hash: Mapped[str | None] = mapped_column(String(64))
    linked_paper_document_id: Mapped[str | None] = mapped_column(String(36))
    creation_timestamp: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    document_version: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[str] = mapped_column(String(200))
    storage_path: Mapped[str] = mapped_column(String(500))


class GenerationLog(Base):
    __tablename__ = "pdf_generation_logs"
    __table_args__ = (Index("ix_pdf_logs_paper", "institution_id", "paper_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    institution_id: Mapped[str] = mapped_column(String(100))
    actor: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str | None] = mapped_column(String(20))
    document_id: Mapped[str | None] = mapped_column(String(36))
    paper_id: Mapped[str | None] = mapped_column(String(100))
    detail: Mapped[str | None] = mapped_column(Text)
