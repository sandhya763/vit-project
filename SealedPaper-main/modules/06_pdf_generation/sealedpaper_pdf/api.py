from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from .auth import KEY_GENERATE, PAPER_GENERATE, Principal, get_principal
from .config import Settings, get_settings
from .db import get_session
from .errors import PaperNotFound, PdfModuleError
from .providers import PaperProvider, get_provider
from .schemas import DocumentMetadata, GenerateRequest, HistoryResponse, VerifyResult
from .service import ANSWER_KEY, PAPER, PdfService

router = APIRouter(prefix="/api/v1/pdf", tags=["pdf"])


def get_service(session: Session = Depends(get_session),
                settings: Settings = Depends(get_settings)) -> PdfService:
    return PdfService(session, settings)


def _generate(kind: str, permission: str, body: GenerateRequest, who: Principal,
              service: PdfService, provider: PaperProvider):
    # Check permission before touching the engine, so outsiders cannot probe paper ids.
    service.require(who, permission, "generate", kind=kind, paper_id=body.paper_id)
    paper = provider.get(body.paper_id, body.generation_id, body.variant_id)
    if (paper.paper_id, paper.generation_id, paper.variant_id) != (
            body.paper_id, body.generation_id, body.variant_id):
        raise PaperNotFound("Paper not found")
    return service.generate(who, paper, kind, body.options, body.proof_manifest)


@router.post("/papers", response_model=DocumentMetadata, status_code=201)
def generate_paper(body: GenerateRequest, who: Principal = Depends(get_principal),
                   service: PdfService = Depends(get_service),
                   provider: PaperProvider = Depends(get_provider)):
    return _generate(PAPER, PAPER_GENERATE, body, who, service, provider)


@router.post("/answer-keys", response_model=DocumentMetadata, status_code=201)
def generate_answer_key(body: GenerateRequest, who: Principal = Depends(get_principal),
                        service: PdfService = Depends(get_service),
                        provider: PaperProvider = Depends(get_provider)):
    return _generate(ANSWER_KEY, KEY_GENERATE, body, who, service, provider)


@router.get("/documents/{document_id}", response_model=DocumentMetadata)
def get_metadata(document_id: str, who: Principal = Depends(get_principal),
                 service: PdfService = Depends(get_service)):
    return service.metadata(who, document_id)


@router.get("/documents/{document_id}/download", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}}})
def download(document_id: str, who: Principal = Depends(get_principal),
             service: PdfService = Depends(get_service)):
    doc, data = service.download(who, document_id)
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{doc.kind}-{doc.document_id}.pdf"',
        "X-Document-SHA256": doc.document_hash,
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/documents/{document_id}/verify", response_model=VerifyResult)
def verify_stored(document_id: str, who: Principal = Depends(get_principal),
                  service: PdfService = Depends(get_service)):
    return service.verify(who, document_id)


@router.post("/documents/{document_id}/verify", response_model=VerifyResult,
             openapi_extra={"requestBody": {"required": True, "content": {
                 "application/pdf": {"schema": {"type": "string", "format": "binary"}}}}})
async def verify_uploaded(document_id: str, request: Request,
                          who: Principal = Depends(get_principal),
                          service: PdfService = Depends(get_service),
                          settings: Settings = Depends(get_settings)):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > settings.max_verify_upload_bytes:
            error = PdfModuleError("File too large")
            error.status_code = 413
            raise error
    return service.verify(who, document_id, bytes(data))


@router.get("/history", response_model=HistoryResponse)
def history(paper_id: str | None = None, limit: int = Query(50, ge=1, le=200),
            offset: int = Query(0, ge=0), who: Principal = Depends(get_principal),
            service: PdfService = Depends(get_service)):
    docs, events = service.history(who, paper_id, limit, offset)
    return HistoryResponse.model_validate({"documents": docs, "events": events}, from_attributes=True)
