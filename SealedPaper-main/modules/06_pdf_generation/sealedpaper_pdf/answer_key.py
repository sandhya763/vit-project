"""Answer-key PDF. Kept apart from renderer.py so answers have no path into the student paper."""
import datetime as dt

from reportlab.platypus import Spacer

from .layout import MARK_COL, NUM_COL, MarksLabel, build_pdf, cover, frame_size, keep_block, para, style
from .renderer import LETTERS
from .schemas import PaperPayload, Question, QuestionType

BANNER = "CONFIDENTIAL — ANSWER KEY — AUTHORISED STAFF ONLY"


def answer_of(q: Question) -> str:
    if not q.has_answer():
        return "Not provided by the question bank."
    if q.type in (QuestionType.MCQ, QuestionType.MSQ):
        return "\n".join(f"{LETTERS[i]}. {o.text}" for i, o in enumerate(q.options)
                         if o.option_id in q.correct_option_ids)
    if q.type == QuestionType.TRUE_FALSE:
        return "True" if q.correct_boolean else "False"
    return q.answer_text or ""


def render_answer_key(paper: PaperPayload, margin_mm: float, created: dt.datetime) -> bytes:
    width, height = frame_size(margin_mm)
    story = cover(paper, width, banner=BANNER)
    stem = style("kq", 10.5, leftIndent=NUM_COL, rightIndent=MARK_COL, bulletIndent=0,
                 bulletFontName="SealedSans", bulletFontSize=10.5)
    ans = style("ka", 10.5, leftIndent=NUM_COL, spaceBefore=3)
    number = 0
    for section in paper.sections:
        heading = [Spacer(1, 14), para(section.heading, style("kh", 12), bold=True)]
        for q in section.questions:
            number += 1
            block = heading + [Spacer(1, 9), MarksLabel(q.marks), para(q.text, stem, bullet=f"{number}."),
                               para(f"Answer: {answer_of(q)}", ans, bold=True)]
            if q.explanation:
                block.append(para(f"Explanation: {q.explanation}", ans))
            story += keep_block(block, width, height)
            heading = []
    return build_pdf(story, paper, margin_mm, f"ANSWER KEY · Variant {paper.variant_id}",
                     f"CONFIDENTIAL · Paper {paper.paper_id}", created)
