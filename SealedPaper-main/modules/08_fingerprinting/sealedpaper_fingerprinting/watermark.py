"""Apply visible, forensic, hidden-text and metadata watermarks to a plaintext PDF."""
from __future__ import annotations

from typing import Literal

import pymupdf
from pydantic import BaseModel, Field

from .forensic import stamp_pdf
from .tokens import TOKEN_RE, make_token
from .validation import PDF_LOCK, InvalidPDF, open_validated

METHOD = "keyed-dot-pattern+hmac-token"
Placement = Literal["footer", "header", "left_margin", "right_margin", "diagonal"]


class WatermarkConfig(BaseModel):
    model_config = {"extra": "forbid"}

    visible: bool = True
    placement: Placement = "footer"
    visible_opacity: float = Field(0.55, ge=0.05, le=1.0)
    font_size: float = Field(7.0, ge=5, le=48)
    label: str = Field("CONFIDENTIAL", max_length=60)
    show_centre_id: bool = False  # explicit opt-in: prints the internal centre ID
    forensic: bool = True
    forensic_opacity: float = Field(0.13, ge=0.08, le=0.22)
    hidden_text: bool = True
    metadata: bool = True


def _content_rects(page: pymupdf.Page) -> list[pymupdf.Rect]:
    rects = [pymupdf.Rect(b[:4]) for b in page.get_text("blocks")]
    rects += [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    page_area = abs(page.rect)
    rects += [d["rect"] for d in page.get_drawings() if abs(d["rect"]) < 0.8 * page_area]
    return rects


def _place_visible(page: pymupdf.Page, text: str, cfg: WatermarkConfig) -> str | None:
    """Draw the visible mark in a margin that holds no content. Returns a warning if none is free."""
    w, h = page.rect.width, page.rect.height
    size = cfg.font_size
    length = pymupdf.get_text_length(text, fontsize=size)
    if cfg.placement == "diagonal":
        size = max(size, 28)
        length = pymupdf.get_text_length(text, fontsize=size)
        size *= min(1.0, 0.8 * (w * w + h * h) ** 0.5 / length)
        length = pymupdf.get_text_length(text, fontsize=size)
        centre = pymupdf.Point(w / 2, h / 2)
        page.insert_text((w / 2 - length / 2, h / 2), text, fontsize=size,
                         fill_opacity=min(cfg.visible_opacity, 0.15),
                         morph=(centre, pymupdf.Matrix(45)))
        return None
    slots = {
        "footer": (pymupdf.Rect((w - length) / 2, h - 8 - size, (w + length) / 2, h - 6), 0),
        "header": (pymupdf.Rect((w - length) / 2, 6, (w + length) / 2, 8 + size), 0),
        "left_margin": (pymupdf.Rect(6, (h - length) / 2, 8 + size, (h + length) / 2), 90),
        "right_margin": (pymupdf.Rect(w - 8 - size, (h - length) / 2, w - 6, (h + length) / 2), 90),
    }
    content = _content_rects(page)
    order = [cfg.placement] + [s for s in slots if s != cfg.placement]
    chosen = next((s for s in order if not any(slots[s][0].intersects(r) for r in content)), None)
    warning = None
    if chosen is None:
        chosen = cfg.placement
        warning = f"page {page.number + 1}: no free margin; visible mark may touch content"
    rect, rotate = slots[chosen]
    point = (rect.x0, rect.y1 - 2) if rotate == 0 else (rect.x1 - 2, rect.y1)
    page.insert_text(point, text, fontsize=size, rotate=rotate, fill_opacity=cfg.visible_opacity)
    return warning


def apply_watermark(original: bytes, *, secret: bytes, code: str, tracking_code: str,
                    config: WatermarkConfig, centre_id: str | None = None,
                    max_bytes: int = 25 * 1024 * 1024,
                    max_pages: int = 200) -> tuple[bytes, int, list[str]]:
    """Return (fingerprinted PDF, page count, warnings). The input bytes are not modified."""
    with PDF_LOCK:
        doc = open_validated(original, max_bytes, max_pages)
        try:
            existing = " ".join(p.get_text() for p in doc) + " " + str(doc.metadata)
            if TOKEN_RE.search(existing):
                raise InvalidPDF("input already carries a fingerprint; supply the original PDF")
            token = make_token(secret, code)
            text = f"{config.label}  {tracking_code}".strip()
            if config.show_centre_id and centre_id:
                text += f"  {centre_id}"
            warnings: list[str] = []
            stamps: dict[tuple[float, float], pymupdf.Document] = {}
            for page in doc:
                if page.rotation:
                    page.remove_rotation()
                if config.visible:
                    warning = _place_visible(page, text, config)
                    if warning:
                        warnings.append(warning)
                if config.forensic:
                    key = (round(page.rect.width, 2), round(page.rect.height, 2))
                    if key not in stamps:
                        stamps[key] = stamp_pdf(secret, code, *key, config.forensic_opacity)
                    page.show_pdf_page(page.rect, stamps[key], 0, overlay=True)
                if config.hidden_text:  # render_mode 3 = invisible but extractable
                    page.insert_text((36, page.rect.height / 2), token, fontsize=4, render_mode=3)
            if config.metadata:
                meta = doc.metadata or {}
                meta["keywords"] = token
                meta["subject"] = f"Tracking {tracking_code}"
                doc.del_xml_metadata()
                doc.set_metadata(meta)
            output = doc.tobytes(garbage=3, deflate=True)
            for stamp in stamps.values():
                stamp.close()
            return output, doc.page_count, warnings
        finally:
            doc.close()
