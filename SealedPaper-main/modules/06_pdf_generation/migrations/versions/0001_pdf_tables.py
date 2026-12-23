"""PDF document and generation log tables"""
from alembic import op
import sqlalchemy as sa

revision = "0001_pdf_tables"
down_revision = None


def upgrade():
    s = sa.String
    op.create_table(
        "pdf_documents",
        sa.Column("document_id", s(36), primary_key=True),
        sa.Column("kind", s(20), nullable=False),
        *[sa.Column(n, s(100), nullable=False) for n in (
            "institution_id", "paper_id", "generation_id", "exam_id", "question_bank_id", "variant_id")],
        sa.Column("document_hash", s(64), nullable=False),
        sa.Column("content_hash", s(64), nullable=False),
        sa.Column("proof_manifest_hash", s(64)),
        sa.Column("linked_paper_document_id", s(36)),
        sa.Column("creation_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("document_version", sa.Integer, nullable=False),
        sa.Column("page_count", sa.Integer, nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("created_by", s(200), nullable=False),
        sa.Column("storage_path", s(500), nullable=False),
        sa.UniqueConstraint("institution_id", "paper_id", "variant_id", "kind", "document_version",
                            name="uq_pdf_document_version"),
    )
    op.create_index("ix_pdf_documents_paper", "pdf_documents", ["institution_id", "paper_id"])
    op.create_table(
        "pdf_generation_logs",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institution_id", s(100), nullable=False),
        sa.Column("actor", s(200), nullable=False),
        sa.Column("action", s(40), nullable=False),
        sa.Column("outcome", s(20), nullable=False),
        sa.Column("kind", s(20)),
        sa.Column("document_id", s(36)),
        sa.Column("paper_id", s(100)),
        sa.Column("detail", sa.Text),
    )
    op.create_index("ix_pdf_logs_paper", "pdf_generation_logs", ["institution_id", "paper_id"])


def downgrade():
    op.drop_table("pdf_generation_logs")
    op.drop_table("pdf_documents")
