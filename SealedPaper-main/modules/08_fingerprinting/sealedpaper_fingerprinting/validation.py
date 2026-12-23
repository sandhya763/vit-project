"""PDF upload validation and the process-wide PyMuPDF lock."""
from __future__ import annotations

import threading

import pymupdf

# PyMuPDF is not thread-safe: every code path that touches it holds this lock.
PDF_LOCK = threading.RLock()

MAX_PAGE_POINTS = 2000
MAX_IMAGE_PIXELS = 50_000_000


class InvalidPDF(ValueError):
    pass


def open_validated(data: bytes, max_bytes: int, max_pages: int) -> pymupdf.Document:
    """Open untrusted bytes after structural and resource-limit checks."""
    if not data:
        raise InvalidPDF("empty file")
    if len(data) > max_bytes:
        raise InvalidPDF("file exceeds the size limit")
    if b"%PDF-" not in data[:1024]:
        raise InvalidPDF("not a PDF file")
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
        if doc.needs_pass or doc.is_encrypted or (doc.metadata or {}).get("encryption"):
            raise InvalidPDF("encrypted PDFs are not accepted; fingerprint/verify plaintext only")
        if not 1 <= doc.page_count <= max_pages:
            raise InvalidPDF("page count outside the allowed range")
        for page in doc:
            if max(page.rect.width, page.rect.height) > MAX_PAGE_POINTS:
                raise InvalidPDF("page dimensions exceed the limit")
            for img in page.get_images(full=True):
                if img[2] * img[3] > MAX_IMAGE_PIXELS:
                    raise InvalidPDF("embedded image exceeds the pixel limit")
    except InvalidPDF:
        raise
    except Exception as exc:  # MuPDF raises several exception types for malformed input
        raise InvalidPDF("PDF could not be parsed") from exc
    return doc
