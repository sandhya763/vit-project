"""Student examination paper. This module only ever sees `PublicPaper` (no answers)."""
import datetime as dt

from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import CondPageBreak, Spacer

from .layout import (MARK_COL, NUM_COL, AnswerLines, MarksLabel, build_pdf, cover, frame_size,
                     height_of, keep_block, para, style)
from .schemas import PublicPaper, PublicQuestion, QuestionType, RenderOptions

LETTERS = "ABCDEFGHIJ"
HINTS = {QuestionType.MCQ: "(Choose one option.)", QuestionType.MSQ: "(Select all that apply.)",
         QuestionType.TRUE_FALSE: "(Mark True or False.)"}


def question_blocks(q: PublicQuestion, number: int, opts: RenderOptions) -> tuple[list, list]:
    """Return (stem and choices, answer space)."""
    body = style("q", 11, leftIndent=NUM_COL, rightIndent=MARK_COL, bulletIndent=0,
                 bulletFontName="SealedSans", bulletFontSize=11, spaceBefore=0)
    hint = style("hint", 9, leftIndent=NUM_COL)
    choice = style("opt", 10.5, leftIndent=NUM_COL + 30, bulletIndent=NUM_COL, rightIndent=MARK_COL,
                   spaceBefore=1)
    head = [Spacer(1, 10), MarksLabel(q.marks), para(q.text, body, bullet=f"{number}.")]
    if q.type in HINTS:
        head.append(para(HINTS[q.type], hint))
    if q.type in (QuestionType.MCQ, QuestionType.MSQ):
        mark = "○" if q.type == QuestionType.MCQ else "☐"
        head += [para(o.text, choice, bullet=f"{mark} {LETTERS[i]}.") for i, o in enumerate(q.options)]
    elif q.type == QuestionType.TRUE_FALSE:
        head += [para("True", choice, bullet="○"), para("False", choice, bullet="○")]
    space: list = []
    if opts.answer_space and q.type in (QuestionType.SHORT, QuestionType.DESCRIPTIVE):
        default = opts.short_answer_lines if q.type == QuestionType.SHORT else opts.descriptive_lines
        lines = default if q.answer_lines is None else q.answer_lines
        if lines:
            space = [AnswerLines(lines)]
    return head, space


def render_paper(paper: PublicPaper, opts: RenderOptions, margin_mm: float,
                 created: dt.datetime) -> bytes:
    width, height = frame_size(margin_mm)
    story = cover(paper, width)
    if paper.instructions:
        story.append(para("Instructions", style("ih", 11), bold=True))
        item = style("ins", 10, leftIndent=20, bulletIndent=4, bulletFontName="SealedSans")
        story += [para(t, item, bullet=f"{i}.") for i, t in enumerate(paper.instructions, 1)]
    number = 0
    for section in paper.sections:
        head = [Spacer(1, 14), para(section.heading, style("sh", 12.5, alignment=TA_CENTER), bold=True)]
        notes = section.instructions
        if section.answer_any:
            rule = f"Answer any {section.answer_any} of the {len(section.questions)} questions."
            notes = f"{rule} {notes}" if notes else rule
        if notes:
            head.append(para(notes, style("sn", 10, alignment=TA_CENTER)))
        for index, question in enumerate(section.questions):
            number += 1
            stem, space = question_blocks(question, number, opts)
            # Reserve room for the first two ruled lines together with the stem.
            reserve = stem + ([AnswerLines(min(2, space[0].count))] if space else [])
            prefix = head if index == 0 else []
            needed = height_of(prefix + reserve, width)
            if index == 0:
                story.append(CondPageBreak(needed if needed <= height * 0.55 else 120))
                story += head
                story += stem if needed <= height * 0.55 else keep_block(stem, width, height)
            else:
                block = keep_block(reserve, width, height)
                story.append(block[0])
                story += stem
            story += space
    end = "*** End of question paper ***"
    if isinstance(story[-1], AnswerLines):
        story[-1].end_label = end
    else:
        story += [Spacer(1, 16), para(end, style("end", 9.5, alignment=TA_CENTER))]
    footer = f"Paper {paper.paper_id} · Exam {paper.exam_id}"
    return build_pdf(story, paper, margin_mm, f"{paper.subject_name} · Variant {paper.variant_id}",
                     footer, created)
