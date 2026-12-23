"""Shared ReportLab layout used by both the paper and the answer key."""
import base64
import datetime as dt
import io

from PIL import Image as PILImage
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, Image,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from . import fonts
from .errors import InvalidPaperData
from .schemas import PaperHeader

INK = HexColor("#111111")
GREY = HexColor("#555555")
RULE = HexColor("#999999")
MARK_COL = 56
NUM_COL = 30


def style(name: str, size: float = 11, **kw) -> ParagraphStyle:
    fonts.chain()
    base = dict(fontName=fonts.BASE, fontSize=size, leading=size * 1.5, textColor=INK,
                shaping=0, allowWidows=0, allowOrphans=0, bulletFontName=fonts.SYMBOL,
                bulletFontSize=size - 1)
    base.update(kw)
    return ParagraphStyle(name, **base)


def para(text: str, st: ParagraphStyle, bullet: str | None = None, bold: bool = False) -> Paragraph:
    body = fonts.markup(text)
    if fonts.needs_shaping(text):  # shape only where required
        st = ParagraphStyle(f"{st.name}-shaped", parent=st, shaping=1)
    return Paragraph(f"<b>{body}</b>" if bold else body, st, bulletText=bullet)


class MarksLabel(Flowable):
    """Zero-height label drawn in the right-hand column beside the following paragraph."""

    def __init__(self, marks: float):
        super().__init__()
        self.label = f"[{marks:g} {'mark' if marks == 1 else 'marks'}]"

    def wrap(self, aw, ah):
        self.width = aw
        return aw, 0

    def draw(self):
        self.canv.setFont(fonts.BASE, 9.5)
        self.canv.setFillColor(GREY)
        self.canv.drawRightString(self.width, -12, self.label)


class AnswerLines(Flowable):
    """Ruled writing space that can continue onto the next page."""
    GAP = 23

    def __init__(self, count: int, indent: float = NUM_COL, end_label: str = ""):
        super().__init__()
        self.count, self.indent, self.end_label = count, indent, end_label

    def wrap(self, aw, ah):
        self.width, self.height = aw, (self.count + bool(self.end_label)) * self.GAP
        return self.width, self.height

    def split(self, aw, ah):
        fit = int(ah // self.GAP)
        fit = min(fit, self.count - 3)  # carry at least three lines over
        if fit < 1:
            return []
        return [AnswerLines(fit, self.indent),
                AnswerLines(self.count - fit, self.indent, self.end_label)]

    def draw(self):
        self.canv.setStrokeColor(RULE)
        self.canv.setLineWidth(0.5)
        for i in range(self.count):
            y = self.height - (i + 1) * self.GAP
            self.canv.line(self.indent, y, self.width, y)
        if self.end_label:
            self.canv.setFont(fonts.BASE, 9.5)
            self.canv.drawCentredString(self.width / 2, 6, self.end_label)


def height_of(flowables, width: float) -> float:
    total = 0
    for f in flowables:
        total += f.wrap(width, 100_000)[1] + f.getSpaceBefore() + f.getSpaceAfter()
    return total


def keep_block(flowables, width: float, frame_height: float) -> list:
    """Start a new page rather than split a block that is short enough to stay whole."""
    needed = height_of(flowables, width)
    limit = frame_height * 0.55
    return [CondPageBreak(needed if needed <= limit else 75), *flowables]


def logo_flowable(data: str) -> Image:
    try:
        raw = base64.b64decode(data.split(",")[-1], validate=True)
        with PILImage.open(io.BytesIO(raw)) as img:
            if img.format not in ("PNG", "JPEG") or img.width * img.height > 16_000_000:
                raise ValueError("unsupported logo")
            img.load()
            w, h = img.size
    except Exception as exc:
        raise InvalidPaperData("logo_base64 must be a valid PNG or JPEG") from exc
    scale = min(60 / h, 180 / w)
    return Image(io.BytesIO(raw), width=w * scale, height=h * scale)


def cover(paper: PaperHeader, width: float, banner: str | None = None) -> list:
    centre = style("centre", 11, alignment=TA_CENTER)
    story: list = []
    if paper.logo_base64:
        story += [logo_flowable(paper.logo_base64), Spacer(1, 4)]
    story.append(para(paper.institution_name, style("inst", 16, alignment=TA_CENTER), bold=True))
    story.append(para(paper.exam_title, style("title", 13, alignment=TA_CENTER), bold=True))
    if banner:
        story.append(para(banner, style("banner", 12, alignment=TA_CENTER, textColor=HexColor("#8b0000")), bold=True))
    story.append(para(f"Variant {paper.variant_id}", centre))
    story.append(Spacer(1, 8))
    left, right = style("l", 10.5), style("r", 10.5, alignment=TA_RIGHT)
    table = Table([
        [para(f"Subject: {paper.subject_name}", left), para(f"Date: {paper.exam_date:%d %B %Y}", right)],
        [para(f"Duration: {duration(paper.duration_minutes)}", left), para(f"Maximum marks: {paper.maximum_marks:g}", right)],
    ], colWidths=[width * 0.62, width * 0.38])
    table.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1, INK), ("LINEBELOW", (0, -1), (-1, -1), 1, INK),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONTNAME", (0, 0), (-1, -1), fonts.BASE)]))
    story += [table, Spacer(1, 8)]
    return story


def duration(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return " ".join(p for p in (f"{h} h" if h else "", f"{m} min" if m else "") if p)


def _one_line(text: str, st: ParagraphStyle, width: float) -> Paragraph:
    """Fit header/footer text on one line, truncating with an ellipsis."""
    candidate = text
    while True:
        p = para(candidate, st)
        if p.wrap(width, 1000)[1] <= st.leading or len(candidate) < 5:
            return p
        candidate = candidate[: int(len(candidate) * 0.9) - 1].rstrip() + "…"


def build_pdf(story: list, paper: PaperHeader, margin_mm: float, header_right: str,
              footer_left: str, created: dt.datetime) -> bytes:
    margin = margin_mm * mm
    page_w, page_h = A4
    width, height = page_w - 2 * margin, page_h - 2 * margin

    class NumberedCanvas(canvas.Canvas):
        """Defers page output so the footer can say 'Page X of Y'."""

        def __init__(self, *args, **kwargs):
            kwargs["initialFontName"] = fonts.BASE  # default Helvetica is not embedded
            super().__init__(*args, **kwargs)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for number, state in enumerate(self._pages, 1):
                self.__dict__.update(state)
                self._decorate(number, total)
                super().showPage()
            super().save()

        def _decorate(self, number, total):
            small = style("hf", 8, textColor=GREY)
            small_r = style("hfr", 8, textColor=GREY, alignment=TA_RIGHT)
            top, bottom = page_h - margin + 14, margin - 26
            for text, st, x, y, w in (
                (paper.institution_name, small, margin, top, width * 0.5),
                (header_right, small_r, margin + width * 0.52, top, width * 0.48),
                (footer_left, small, margin, bottom, width * 0.78),
                (f"Page {number} of {total}", small_r, margin + width * 0.8, bottom, width * 0.2),
            ):
                _one_line(text, st, w).drawOn(self, x, y)
            self.setStrokeColor(RULE)
            self.setLineWidth(0.5)
            self.line(margin, page_h - margin + 10, page_w - margin, page_h - margin + 10)
            self.line(margin, margin - 10, page_w - margin, margin - 10)

    buffer = io.BytesIO()
    doc = BaseDocTemplate(buffer, pagesize=A4, leftMargin=margin, rightMargin=margin,
                          topMargin=margin, bottomMargin=margin, initialFontName=fonts.BASE)
    frame = Frame(margin, margin, width, height, leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0, id="body")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame])])
    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()


def frame_size(margin_mm: float) -> tuple[float, float]:
    return A4[0] - 2 * margin_mm * mm, A4[1] - 2 * margin_mm * mm
