"""Render the sample PDFs from samples/source/*.json through the real service."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from sealedpaper_pdf import auth
from sealedpaper_pdf.config import Settings
from sealedpaper_pdf.models import Base
from sealedpaper_pdf.providers import parse_payload
from sealedpaper_pdf.service import ANSWER_KEY, PAPER, PdfService

who = auth.Principal("sample-script", "INST-001", frozenset({
    auth.PAPER_GENERATE, auth.PAPER_DOWNLOAD, auth.KEY_GENERATE, auth.KEY_DOWNLOAD}))

with tempfile.TemporaryDirectory() as tmp:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    records = {}
    with Session(engine, expire_on_commit=False) as session:
        service = PdfService(session, Settings(storage_dir=Path(tmp)))
        for source in sorted((ROOT / "samples" / "source").glob("*.json")):
            paper = parse_payload(json.loads(source.read_text(encoding="utf-8")))
            for kind in (PAPER, ANSWER_KEY):
                doc = service.generate(who, paper, kind)
                name = f"sample_{kind}_variant_{paper.variant_id}.pdf"
                shutil.copy(Path(tmp) / doc.storage_path, ROOT / "samples" / name)
                handoff = service.handoff(who, doc.document_id)
                records[name] = handoff.metadata.model_dump(mode="json")
                print(name, doc.page_count, "pages")
    (ROOT / "samples" / "sample_metadata.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
