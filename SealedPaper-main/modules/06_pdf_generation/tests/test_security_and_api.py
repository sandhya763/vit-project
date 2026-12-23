import time

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sealedpaper_pdf import auth
from sealedpaper_pdf.config import get_settings
from sealedpaper_pdf.db import get_session
from sealedpaper_pdf.errors import DocumentNotFound, IntegrityFailure
from sealedpaper_pdf.integrity import read_embedded_ids, sha256
from sealedpaper_pdf.main import app
from sealedpaper_pdf.providers import parse_payload
from sealedpaper_pdf.service import ANSWER_KEY, PAPER, Forbidden

from conftest import ALL, STUDENT_SIDE, flat, raw

BODY = {"paper_id": "PAPER-CS401-001", "generation_id": "GEN-20261223-001", "variant_id": "A"}
SECRETS = ["Collision resistance concerns", "Untrusted input changes query", "Answer:",
           "Explanation:", "ANSWER KEY", "time-locked key release"]


def test_student_paper_never_contains_answers(make):
    _, pdf = make()
    assert not any(s in flat(pdf) for s in SECRETS)
    public = parse_payload(raw()).to_public().model_dump_json()
    for field in ("correct_option_ids", "correct_boolean", "answer_text", "explanation"):
        assert field not in public


def test_answer_key_is_separate_and_linked(make):
    paper, _ = make()
    key, pdf = make(kind=ANSWER_KEY)
    assert key.linked_paper_document_id == paper.document_id
    assert key.storage_path.startswith("answer_key/")
    text = flat(pdf)
    assert "CONFIDENTIAL" in text and "Answer: B. Collision resistance" in text
    assert "Answer: False" in text and "Input filtering alone" in text


def test_answer_key_access_restrictions(service, make):
    key, _ = make(kind=ANSWER_KEY)
    limited = auth.Principal("clerk", "INST-001", STUDENT_SIDE)
    with pytest.raises(Forbidden):
        service.generate(limited, parse_payload(raw()), ANSWER_KEY)
    for call in (service.download, service.metadata, service.verify):
        with pytest.raises(DocumentNotFound):  # existence is not revealed
            call(limited, key.document_id)
    docs, events = service.history(limited, None, 50, 0)
    assert not docs and all(e.kind != ANSWER_KEY for e in events)
    outsider = auth.Principal("other", "INST-999", ALL)
    with pytest.raises(DocumentNotFound):
        service.download(outsider, key.document_id)


def test_hash_metadata_and_versions(service, admin, make):
    manifest = {"root": "abc", "items": [1, 2]}
    first, pdf = make(proof_manifest=manifest)
    second, _ = make()
    assert first.document_hash == sha256(pdf) and first.size_bytes == len(pdf)
    assert (first.document_version, second.document_version) == (1, 2)
    assert first.proof_manifest_hash and second.proof_manifest_hash is None
    ids = read_embedded_ids(pdf)
    for name in ("paper_id", "generation_id", "exam_id", "variant_id", "document_id"):
        assert ids[name] == getattr(first, name)
    handoff = service.handoff(admin, first.document_id)
    assert handoff.pdf_bytes == pdf and handoff.metadata.document_hash == first.document_hash


def test_integrity_verification_detects_tampering(service, admin, make):
    doc, pdf = make()
    assert service.verify(admin, doc.document_id).valid
    assert not service.verify(admin, doc.document_id, pdf + b" ").valid
    (service.settings.storage_dir / doc.storage_path).write_bytes(pdf[:-1] + b"X")
    assert not service.verify(admin, doc.document_id).valid
    with pytest.raises(IntegrityFailure):
        service.download(admin, doc.document_id)


@pytest.fixture
def client(engine, settings):
    def session():
        with Session(engine, expire_on_commit=False) as s:
            yield s

    app.dependency_overrides.update({get_session: session, get_settings: lambda: settings})
    yield TestClient(app)
    app.dependency_overrides.clear()


def bearer(settings, permissions=ALL, secret=None, **claims):
    payload = {"sub": "u1", "institution_id": "INST-001", "permissions": sorted(permissions),
               "aud": settings.jwt_audience, "iss": settings.jwt_issuer,
               "exp": int(time.time()) + 600, **claims}
    token = jwt.encode(payload, secret or settings.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_api_end_to_end(client, settings):
    h = bearer(settings)
    created = client.post("/api/v1/pdf/papers", json=BODY, headers=h)
    assert created.status_code == 201, created.text
    meta = created.json()
    url = f"/api/v1/pdf/documents/{meta['document_id']}"
    assert client.get(url, headers=h).json()["document_hash"] == meta["document_hash"]
    download = client.get(url + "/download", headers=h)
    assert download.headers["content-type"] == "application/pdf"
    assert sha256(download.content) == meta["document_hash"]
    assert client.get(url + "/verify", headers=h).json()["valid"]
    assert client.post(url + "/verify", content=download.content, headers=h).json()["valid"]
    assert not client.post(url + "/verify", content=b"%PDF-bad", headers=h).json()["valid"]
    assert client.post("/api/v1/pdf/answer-keys", json=BODY, headers=h).status_code == 201
    history = client.get("/api/v1/pdf/history?paper_id=PAPER-CS401-001", headers=h).json()
    assert {d["kind"] for d in history["documents"]} == {PAPER, ANSWER_KEY}
    assert any(e["action"] == "download" for e in history["events"])
    assert client.post("/api/v1/pdf/papers", json={**BODY, "paper_id": "missing"},
                       headers=h).status_code == 404


def test_api_authentication_and_permissions(client, settings):
    key_url = "/api/v1/pdf/answer-keys"
    assert client.post(key_url, json=BODY).status_code == 401
    for bad in (bearer(settings, secret="z" * 40), bearer(settings, exp=1),
                bearer(settings, aud="other")):
        assert client.post(key_url, json=BODY, headers=bad).status_code == 401
    limited = bearer(settings, STUDENT_SIDE)
    assert client.post(key_url, json=BODY, headers=limited).status_code == 403
    made = client.post(key_url, json=BODY, headers=bearer(settings)).json()
    for suffix in ("", "/download", "/verify"):
        response = client.get(f"/api/v1/pdf/documents/{made['document_id']}{suffix}", headers=limited)
        assert response.status_code == 404
