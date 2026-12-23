"""Hashing, PDF metadata and post-render checks."""
import datetime as dt
import hashlib
import json

import pymupdf

from .errors import IntegrityFailure


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_hash(obj) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return sha256(text.encode("utf-8"))


def finalise(pdf: bytes, title: str, ids: dict, created: dt.datetime) -> tuple[bytes, int]:
    """Write metadata, check layout, and return the final bytes and page count.

    The hash is taken over the returned bytes, so nothing may modify them afterwards.
    """
    stamp = created.strftime("D:%Y%m%d%H%M%S+00'00'")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        doc.set_metadata({
            "title": title, "author": "SealedPaper", "subject": "Examination document",
            "keywords": json.dumps(ids, sort_keys=True, separators=(",", ":")),
            "creator": "SealedPaper PDF module", "producer": "ReportLab + PyMuPDF",
            "creationDate": stamp, "modDate": stamp,
        })
        check_bounds(doc)
        return doc.tobytes(garbage=3, deflate=True), doc.page_count


def check_bounds(doc: "pymupdf.Document", tolerance: float = 2.0) -> None:
    """Fail closed if any text falls outside its page (clipped content)."""
    for page in doc:
        limit = page.rect + (-tolerance, -tolerance, tolerance, tolerance)
        for block in page.get_text("blocks", clip=pymupdf.INFINITE_RECT()):
            x0, y0, x1, y1 = block[:4]
            if x0 < limit.x0 or y0 < limit.y0 or x1 > limit.x1 or y1 > limit.y1:
                raise IntegrityFailure(f"Text is clipped on page {page.number + 1}")


def read_embedded_ids(pdf: bytes) -> dict:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return json.loads(doc.metadata["keywords"])
