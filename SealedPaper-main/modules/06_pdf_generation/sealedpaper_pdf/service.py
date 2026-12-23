"""Generation, storage, retrieval and verification. Usable with or without the API."""
import datetime as dt
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .answer_key import render_answer_key
from .auth import (KEY_DOWNLOAD, KEY_GENERATE, KEY_READ, PAPER_DOWNLOAD, PAPER_GENERATE,
                   PAPER_READ, Principal)
from .config import Settings
from .errors import DocumentNotFound, IntegrityFailure, InvalidPaperData, PaperNotFound, PdfModuleError
from .integrity import canonical_hash, finalise, sha256
from .models import Document, GenerationLog
from .renderer import render_paper
from .schemas import DocumentMetadata, PaperPayload, RenderOptions, VerifyResult

PAPER = "question_paper"
ANSWER_KEY = "answer_key"


class Forbidden(PdfModuleError):
    status_code = 403


@dataclass(frozen=True)
class DocumentHandoff:
    """Input for the encryption (Account 7) and fingerprinting (Account 8) modules."""
    metadata: DocumentMetadata
    pdf_bytes: bytes


class PdfService:
    def __init__(self, session: Session, settings: Settings):
        self.session, self.settings = session, settings

    # -- logging and access --------------------------------------------------
    def log(self, who: Principal, action: str, outcome: str, *, kind=None, document_id=None,
            paper_id=None, detail=None) -> None:
        self.session.add(GenerationLog(
            timestamp=dt.datetime.now(dt.timezone.utc), institution_id=who.institution_id,
            actor=who.user_id, action=action, outcome=outcome, kind=kind,
            document_id=document_id, paper_id=paper_id, detail=detail and detail[:1000]))
        self.session.commit()

    def require(self, who: Principal, permission: str, action: str, **context) -> None:
        if not who.can(permission):
            self.log(who, action, "denied", **context)
            raise Forbidden("Insufficient permission")

    def _document(self, who: Principal, document_id: str, action: str, paper_perm: str,
                  key_perm: str) -> Document:
        doc = self.session.get(Document, document_id)
        if doc is None or doc.institution_id != who.institution_id:
            raise DocumentNotFound("Document not found")
        needed = key_perm if doc.kind == ANSWER_KEY else paper_perm
        if not who.can(needed):
            self.log(who, action, "denied", kind=doc.kind, document_id=doc.document_id,
                     paper_id=doc.paper_id)
            # Do not confirm that an answer key exists to someone who may not see it.
            if doc.kind == ANSWER_KEY:
                raise DocumentNotFound("Document not found")
            raise Forbidden("Insufficient permission")
        return doc

    # -- generation -------------------------------------------------------------
    def generate(self, who: Principal, paper: PaperPayload, kind: str = PAPER,
                 options: RenderOptions | None = None, proof_manifest: dict | None = None) -> Document:
        if kind not in (PAPER, ANSWER_KEY):
            raise ValueError("unknown document kind")
        action = "generate"
        context = {"kind": kind, "paper_id": paper.paper_id}
        self.require(who, KEY_GENERATE if kind == ANSWER_KEY else PAPER_GENERATE, action, **context)
        if paper.institution_id and paper.institution_id != who.institution_id:
            self.log(who, action, "denied", detail="institution mismatch", **context)
            raise PaperNotFound("Paper not found")
        options = options or RenderOptions()
        margin = options.margin_mm or self.settings.margin_mm
        try:
            content_hash = canonical_hash(paper.to_public().model_dump(mode="json"))
            for attempt in range(3):
                try:
                    return self._create(who, paper, kind, options, margin, content_hash, proof_manifest)
                except IntegrityError:  # concurrent request took this version number
                    self.session.rollback()
                    if attempt == 2:
                        raise
        except PdfModuleError as exc:
            self.log(who, action, "failed", detail=str(exc), **context)
            raise
        except Exception as exc:
            self.session.rollback()
            self.log(who, action, "failed", detail=type(exc).__name__, **context)
            raise InvalidPaperData("The paper could not be rendered") from exc

    def _create(self, who, paper, kind, options, margin, content_hash, proof_manifest) -> Document:
        same = (Document.institution_id == who.institution_id, Document.paper_id == paper.paper_id,
                Document.variant_id == paper.variant_id)
        version = 1 + (self.session.scalar(
            select(func.max(Document.document_version)).where(*same, Document.kind == kind)) or 0)
        linked = None
        if kind == ANSWER_KEY:
            linked = self.session.scalar(
                select(Document.document_id)
                .where(*same, Document.kind == PAPER, Document.content_hash == content_hash)
                .order_by(Document.document_version.desc()).limit(1))
        created = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        document_id = str(uuid.uuid4())
        if kind == PAPER:
            raw = render_paper(paper.to_public(), options, margin, created)
        else:
            raw = render_answer_key(paper, margin, created)
        ids = {"document_id": document_id, "document_type": kind, "paper_id": paper.paper_id,
               "generation_id": paper.generation_id, "exam_id": paper.exam_id,
               "question_bank_id": paper.question_bank_id, "variant_id": paper.variant_id,
               "document_version": version}
        title = f"{paper.exam_title} — Variant {paper.variant_id}" + (
            " — ANSWER KEY" if kind == ANSWER_KEY else "")
        pdf, pages = finalise(raw, title, ids, created)

        relative = Path(kind) / f"{document_id}.pdf"
        target = self.settings.storage_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".tmp")
        temp.write_bytes(pdf)
        os.replace(temp, target)
        doc = Document(
            document_id=document_id, kind=kind, institution_id=who.institution_id,
            paper_id=paper.paper_id, generation_id=paper.generation_id, exam_id=paper.exam_id,
            question_bank_id=paper.question_bank_id, variant_id=paper.variant_id,
            document_hash=sha256(pdf), content_hash=content_hash,
            proof_manifest_hash=canonical_hash(proof_manifest) if proof_manifest is not None else None,
            linked_paper_document_id=linked, creation_timestamp=created, document_version=version,
            page_count=pages, size_bytes=len(pdf), created_by=who.user_id,
            storage_path=relative.as_posix())
        try:
            self.session.add(doc)
            self.session.flush()
            self.log(who, "generate", "success", kind=kind, document_id=document_id,
                     paper_id=paper.paper_id)  # commits document and log together
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return doc

    # -- retrieval --------------------------------------------------------------
    def metadata(self, who: Principal, document_id: str) -> Document:
        return self._document(who, document_id, "read_metadata", PAPER_READ, KEY_READ)

    def _read(self, doc: Document) -> bytes | None:
        try:
            return (self.settings.storage_dir / doc.storage_path).read_bytes()
        except FileNotFoundError:
            return None

    def download(self, who: Principal, document_id: str) -> tuple[Document, bytes]:
        doc = self._document(who, document_id, "download", PAPER_DOWNLOAD, KEY_DOWNLOAD)
        data = self._read(doc)
        ok = data is not None and sha256(data) == doc.document_hash
        self.log(who, "download", "success" if ok else "integrity_failed", kind=doc.kind,
                 document_id=doc.document_id, paper_id=doc.paper_id)
        if not ok:
            raise IntegrityFailure("Stored file is missing or does not match its recorded hash")
        return doc, data

    def verify(self, who: Principal, document_id: str, uploaded: bytes | None = None) -> VerifyResult:
        doc = self._document(who, document_id, "verify", PAPER_READ, KEY_READ)
        data = self._read(doc) if uploaded is None else uploaded
        actual = sha256(data) if data is not None else None
        valid = actual == doc.document_hash
        self.log(who, "verify", "success" if valid else "mismatch", kind=doc.kind,
                 document_id=doc.document_id, paper_id=doc.paper_id)
        return VerifyResult(document_id=doc.document_id, valid=valid, expected_hash=doc.document_hash,
                            actual_hash=actual, source="stored" if uploaded is None else "uploaded")

    def history(self, who: Principal, paper_id: str | None, limit: int, offset: int):
        if not (who.can(PAPER_READ) or who.can(KEY_READ)):
            self.log(who, "history", "denied", paper_id=paper_id)
            raise Forbidden("Insufficient permission")
        kinds = [k for k, p in ((PAPER, PAPER_READ), (ANSWER_KEY, KEY_READ)) if who.can(p)]
        docs = select(Document).where(Document.institution_id == who.institution_id,
                                      Document.kind.in_(kinds))
        logs = select(GenerationLog).where(GenerationLog.institution_id == who.institution_id,
                                           GenerationLog.kind.in_(kinds))
        if paper_id:
            docs = docs.where(Document.paper_id == paper_id)
            logs = logs.where(GenerationLog.paper_id == paper_id)
        docs = docs.order_by(Document.creation_timestamp.desc(), Document.document_version.desc())
        logs = logs.order_by(GenerationLog.id.desc())
        return (list(self.session.scalars(docs.limit(limit).offset(offset))),
                list(self.session.scalars(logs.limit(limit).offset(offset))))

    def handoff(self, who: Principal, document_id: str) -> DocumentHandoff:
        """Verified bytes plus metadata; same permission as download."""
        doc, data = self.download(who, document_id)
        return DocumentHandoff(DocumentMetadata.model_validate(doc), data)
