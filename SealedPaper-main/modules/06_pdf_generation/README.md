# SealedPaper — Module 06: PDF Generation

Turns generation-engine output into print-ready A4 question papers and separate answer keys,
with versioning, SHA-256 integrity checks and generation logs.
It does no encryption, watermarking, fingerprinting or blockchain work.

**Read first:** the existing paper engine, auth module and Account 5/7/8 code were not available when
this was built. They connect through adapters written against an assumed contract. See
`docs/INTEGRATION.md` and check it against your real code.

## Setup

Needs Python 3.11+ and PostgreSQL. First create the database:

    CREATE USER sealedpaper WITH PASSWORD 'change-me';
    CREATE DATABASE sealedpaper OWNER sealedpaper;

### Linux

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env          # set the database URL and JWT secret
    alembic upgrade head
    mkdir -p var/papers && cp samples/source/*.json var/papers/
    uvicorn sealedpaper_pdf.main:app --reload

### Windows (PowerShell)

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    Copy-Item .env.example .env   # set the database URL and JWT secret
    alembic upgrade head
    New-Item -ItemType Directory -Force var\papers
    Copy-Item samples\source\*.json var\papers\
    uvicorn sealedpaper_pdf.main:app --reload

API docs are served at http://localhost:8000/docs.

## Tests and samples

    pytest                                 # in-memory SQLite, no server needed
    python scripts/generate_samples.py     # rebuilds samples/*.pdf

To test against PostgreSQL, set `TEST_DATABASE_URL` to a **disposable** database (tests drop the tables).
Tested on Linux with Python 3.12 and PostgreSQL 16. The Windows steps have not been run.

## Layout

| Path | Purpose |
|---|---|
| `sealedpaper_pdf/schemas.py` | Input contract and response models |
| `renderer.py`, `answer_key.py`, `layout.py`, `fonts.py` | PDF rendering |
| `service.py`, `integrity.py`, `models.py` | Storage, versions, hashes, logs |
| `api.py`, `auth.py`, `providers.py` | Endpoints and adapters |
| `migrations/` | Alembic migration (own version table, `pdf_alembic_version`) |

## Security behaviour

* The student renderer receives a type with no answer or explanation fields.
* Answer keys need separate permissions. Without them, a key looks like a missing document (404).
* Documents are scoped to the caller's institution.
* Downloads are re-hashed and refused if the file changed.
* SHA-256 detects changes against the database record. It does not protect against someone who can
  alter both the file and the database; signing belongs in a later module.
* Stored PDFs and paper source files are **plaintext** until Account 7 encrypts them. Restrict access
  to both folders, serve only over TLS, and remove plaintext under your retention policy.
* The proof manifest is supplied by the caller and only its hash is recorded. It is not validated.

## Limits

* Scripts: Latin, Greek, Cyrillic, Tamil, Devanagari and common symbols. Other characters are rejected
  rather than printed as blanks. Right-to-left and CJK text are not supported.
* In text containing Tamil or Hindi, put a space between an Indic word and a symbol from a fallback font.
* Text only: no images, tables or equation layout inside questions.
* Writing space follows `answer_lines`, or the request defaults (3 short, 10 descriptive).

Fonts: Noto (SIL OFL; SealedSans is a merge of Noto Sans, Tamil and Devanagari) and DejaVu.
Licence texts are in `sealedpaper_pdf/fonts/`. Check the PyMuPDF (AGPL or commercial) licence
before distributing a closed-source product.
