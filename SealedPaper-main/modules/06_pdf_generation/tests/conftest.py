import copy
import json
import os
import sys
from pathlib import Path

import pymupdf
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sealedpaper_pdf import auth
from sealedpaper_pdf.config import Settings
from sealedpaper_pdf.models import Base
from sealedpaper_pdf.providers import parse_payload
from sealedpaper_pdf.service import PdfService

ALL = frozenset({auth.PAPER_GENERATE, auth.PAPER_READ, auth.PAPER_DOWNLOAD,
                 auth.KEY_GENERATE, auth.KEY_READ, auth.KEY_DOWNLOAD})
STUDENT_SIDE = frozenset({auth.PAPER_GENERATE, auth.PAPER_READ, auth.PAPER_DOWNLOAD})
SAMPLES = {v: next((ROOT / "samples" / "source").glob(f"*__{v}.json")) for v in "AB"}


def raw(variant="A") -> dict:
    return json.loads(SAMPLES[variant].read_text(encoding="utf-8"))


def one_question(question: dict, **overrides) -> dict:
    data = copy.deepcopy(raw())
    data["sections"] = [{"heading": "Part A", "questions": [question]}]
    data["maximum_marks"] = question["marks"]
    data.update(overrides)
    return data


def text_of(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return "\n".join(page.get_text() for page in doc)


def flat(pdf: bytes) -> str:
    return " ".join(text_of(pdf).split())


@pytest.fixture
def engine():
    url = os.getenv("TEST_DATABASE_URL")  # point at a disposable PostgreSQL database
    engine = create_engine(url) if url else create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def settings(tmp_path):
    return Settings(storage_dir=tmp_path / "docs", paper_source_dir=ROOT / "samples" / "source",
                    jwt_secret="t" * 40)


@pytest.fixture
def service(engine, settings):
    with Session(engine, expire_on_commit=False) as session:
        yield PdfService(session, settings)


@pytest.fixture
def admin():
    return auth.Principal("admin", "INST-001", ALL)


@pytest.fixture
def make(service, admin):
    """make(data, kind=...) -> (record, pdf bytes)"""
    def _make(data=None, who=None, **kw):
        who = who or admin
        doc = service.generate(who, parse_payload(data or raw()), **kw)
        return doc, (service.settings.storage_dir / doc.storage_path).read_bytes()
    return _make
