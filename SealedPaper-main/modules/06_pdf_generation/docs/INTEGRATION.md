# Integration

## 1. Paper-generation engine
Implement `get(paper_id, generation_id, variant_id) -> PaperPayload` and override the provider:

```python
from sealedpaper_pdf.main import install
from sealedpaper_pdf.providers import get_provider, parse_payload

class EngineProvider:
    def get(self, paper_id, generation_id, variant_id):
        data = engine_lookup(paper_id, generation_id, variant_id)  # your code
        return parse_payload(data)

install(existing_app)
existing_app.dependency_overrides[get_provider] = EngineProvider
```

`samples/source/*.json` shows the assumed shape. Map engine field names in the adapter.
Unknown fields are rejected. Question and option order is printed exactly as supplied.
Each variant needs its own `variant_id`. Raise `PaperNotFound` for unknown papers.

## 2. Authentication

```python
from sealedpaper_pdf.auth import get_principal, Principal
existing_app.dependency_overrides[get_principal] = my_dependency  # returns Principal(user_id, institution_id, frozenset)
```

Without an override the module verifies its own HS256 JWT (see `API.md`).

## 3. Database
`alembic upgrade head` creates `pdf_documents` and `pdf_generation_logs`.
Override `sealedpaper_pdf.db.get_session` to share your session factory.

## 4. Account 5 (proof manifest)
Pass any JSON object as `proof_manifest`. Its canonical SHA-256 is stored.

## 5. Accounts 7 and 8 (encryption, fingerprinting)

```python
handoff = PdfService(session, settings).handoff(principal, document_id)
handoff.pdf_bytes   # verified, unencrypted, unwatermarked
handoff.metadata    # DocumentMetadata, including document_hash
```

Suggested order: fingerprint, then encrypt. Both change the bytes, so record each output's own hash
with `document_hash` as its parent. Do not overwrite the files in this module's storage.
