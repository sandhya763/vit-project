"""Adapter to the existing paper-generation engine (not re-implemented here)."""
import json
from pathlib import Path
from typing import Protocol

from fastapi import Depends
from pydantic import ValidationError

from .config import Settings, get_settings
from .errors import InvalidPaperData, PaperNotFound
from .schemas import PaperPayload


class PaperProvider(Protocol):
    def get(self, paper_id: str, generation_id: str, variant_id: str) -> PaperPayload: ...


def parse_payload(data: dict) -> PaperPayload:
    try:
        return PaperPayload.model_validate(data)
    except ValidationError as exc:
        # Messages only: never echo input values, which may contain answers.
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'paper'}: {e['msg']}"
                             for e in exc.errors()[:10])
        raise InvalidPaperData(problems) from None


class JsonDirectoryProvider:
    """Default provider: <root>/<paper_id>__<generation_id>__<variant_id>.json"""

    def __init__(self, root: Path):
        self.root = Path(root)

    def get(self, paper_id: str, generation_id: str, variant_id: str) -> PaperPayload:
        path = self.root / f"{paper_id}__{generation_id}__{variant_id}.json"
        if not path.is_file():
            raise PaperNotFound("Paper not found")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise InvalidPaperData("Paper source is not valid UTF-8 JSON") from None
        return parse_payload(data)


def get_provider(settings: Settings = Depends(get_settings)) -> PaperProvider:
    """FastAPI dependency. Override with an adapter around the generation engine."""
    return JsonDirectoryProvider(settings.paper_source_dir)
