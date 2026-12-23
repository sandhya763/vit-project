# API

Base path `/api/v1/pdf`. All requests need `Authorization: Bearer <JWT>` (HS256) with claims
`sub`, `institution_id`, `permissions` (list), `aud`, `iss`, `exp`. Full schema: `openapi.json`.

| Method and path | Permission (paper / answer key) | Result |
|---|---|---|
| POST `/papers` | `paper:generate` | 201 metadata |
| POST `/answer-keys` | `answerkey:generate` | 201 metadata |
| GET `/documents/{document_id}` | `paper:read` / `answerkey:read` | metadata |
| GET `/documents/{document_id}/download` | `paper:download` / `answerkey:download` | PDF, `X-Document-SHA256` header |
| GET `/documents/{document_id}/verify` | `paper:read` / `answerkey:read` | checks the stored file |
| POST `/documents/{document_id}/verify` | same | checks the raw `application/pdf` body |
| GET `/history?paper_id=&limit=&offset=` | `paper:read` and/or `answerkey:read` | `documents`, `events` (only permitted kinds) |

## Generate request (both POST endpoints)

```json
{
  "paper_id": "PAPER-CS401-001",
  "generation_id": "GEN-20261223-001",
  "variant_id": "A",
  "options": {"margin_mm": 18, "answer_space": true, "short_answer_lines": 3, "descriptive_lines": 10},
  "proof_manifest": {"optional": "object from Account 5"}
}
```

Content is loaded server-side from the paper provider; clients cannot submit question text.
Generating again creates a new `document_version` and keeps earlier ones.

## Metadata record

`document_id, kind, paper_id, generation_id, exam_id, question_bank_id, variant_id, document_hash,
creation_timestamp, document_version, content_hash, linked_paper_document_id, proof_manifest_hash,
page_count, size_bytes, created_by`

`content_hash` covers the student-visible content. An answer key's `linked_paper_document_id` is the
newest paper with the same `content_hash`, or null if that paper has not been generated.

## Errors

401 not authenticated · 403 missing permission · 404 unknown, other institution, or hidden answer key ·
409 integrity failure · 413 upload too large · 422 invalid paper data or unsupported text
