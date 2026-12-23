import base64
import io

import pymupdf
import pytest
from PIL import Image

from sealedpaper_pdf.errors import IntegrityFailure, InvalidPaperData, UnsupportedText
from sealedpaper_pdf.integrity import check_bounds
from sealedpaper_pdf.providers import parse_payload
from sealedpaper_pdf.schemas import RenderOptions

from conftest import flat, one_question, raw, text_of


def descriptive(**kw):
    return {"question_id": "D1", "type": "descriptive", "text": "Explain.", "marks": 10, **kw}


def ruled_lines(pdf):
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return sum(1 for page in doc for d in page.get_drawings() for i in d["items"]
                   if i[0] == "l" and abs(i[1].y - i[2].y) < 0.1
                   and abs(i[1].x - (18 * 72 / 25.4 + 30)) < 1)


def test_pdf_is_a4_with_header_fields(make):
    doc, pdf = make()
    with pymupdf.open(stream=pdf, filetype="pdf") as d:
        assert d.page_count == doc.page_count > 1
        assert abs(d[0].rect.width - 595.28) < 1 and abs(d[0].rect.height - 841.89) < 1
        for i, page in enumerate(d, 1):
            assert f"Page {i} of {d.page_count}" in page.get_text()
    text = flat(pdf)
    for expected in ("Sample Institute of Engineering and Technology", "End Semester Examination",
                     "28 December 2026", "Duration: 3 h", "Maximum marks: 46", "Instructions"):
        assert expected in text


def test_multiple_sections_in_order(make):
    text = flat(make()[1])
    assert text.index("Part A") < text.index("Part B") < text.index("Part C")
    assert "Answer any 2 of the 3 questions." in text


def test_mcq_and_msq_formatting(make):
    text = flat(make()[1])
    assert "(Choose one option.)" in text and "(Select all that apply.)" in text
    assert "○ A. Pre-image resistance" in text and "☐ A. AES" in text
    assert "[2 marks]" in text and "[1 mark]" in text


@pytest.mark.parametrize("lines", [0, 7, 60])
def test_descriptive_writing_space(make, lines):
    _, pdf = make(one_question(descriptive(answer_lines=lines)))
    assert ruled_lines(pdf) == lines


def test_answer_space_can_be_disabled(make):
    _, pdf = make(one_question(descriptive()), options=RenderOptions(answer_space=False))
    assert ruled_lines(pdf) == 0


def test_page_breaks_keep_every_question(make):
    data = raw()
    data["sections"] = [{"heading": "Bulk", "questions": [
        {"question_id": f"q{i}", "type": "mcq", "marks": 1, "text": f"Marker-{i:03d} question text?",
         "options": [{"option_id": "a", "text": "Yes"}, {"option_id": "b", "text": "No"}]}
        for i in range(80)]}]
    data["maximum_marks"] = 80
    doc, pdf = make(data)
    text = text_of(pdf)
    assert doc.page_count > 4
    assert all(text.count(f"Marker-{i:03d}") == 1 for i in range(80))
    with pymupdf.open(stream=pdf, filetype="pdf") as d:  # options stay with their stem
        for page in d:
            body = page.get_text()
            assert body.count("Marker-") == body.count("Yes")


def test_long_question_spans_pages_without_loss(make):
    words = " ".join(f"w{i:05d}" for i in range(2500))
    doc, pdf = make(one_question(descriptive(text=words + " " + "x" * 600 + " FINAL")))
    text = text_of(pdf)
    assert doc.page_count >= 3 and "w00000" in text and "w02499" in text and "FINAL" in text
    with pymupdf.open(stream=pdf, filetype="pdf") as d:
        check_bounds(d)
        for page in d:  # no overlapping text lines
            boxes = [pymupdf.Rect(line["bbox"]) for b in page.get_text("dict")["blocks"]
                     for line in b.get("lines", [])]
            boxes.sort(key=lambda r: r.y0)
            for i, a in enumerate(boxes):
                for b in boxes[i + 1:]:
                    both = a & b
                    assert both.is_empty or both.height < 0.45 * min(a.height, b.height)


def test_unicode_is_rendered_with_embedded_fonts(make):
    q = descriptive(text="Greek αβγ, maths ∑ ≤ √ ∫, Cyrillic Ж, markup <b>&amp;</b>\nதமிழ் வினா. हिन्दी प्रश्न।")
    _, pdf = make(one_question(q))
    text = text_of(pdf)
    for expected in ("αβγ", "∑", "≤", "Ж", "<b>&amp;</b>"):
        assert expected in text
    assert "\ufffd" not in text
    with pymupdf.open(stream=pdf, filetype="pdf") as d:
        fonts = [f for page in d for f in page.get_fonts()]
        assert any("SealedSans" in f[3] for f in fonts)
        for xref, ext, *_ in fonts:
            assert d.extract_font(xref)[3], "font is not embedded"


@pytest.mark.parametrize("bad", ["Arabic سؤال", "CJK 漢字", "தமிழ்≤x"])
def test_unrenderable_text_is_refused_not_blanked(make, bad):
    with pytest.raises(UnsupportedText):
        make(one_question(descriptive(text=bad)))


def test_variants_preserve_their_own_order(make):
    a, pdf_a = make(raw("A"))
    b, pdf_b = make(raw("B"))
    assert (a.variant_id, b.variant_id) == ("A", "B")
    assert a.document_id != b.document_id and a.document_hash != b.document_hash
    ta, tb = flat(pdf_a), flat(pdf_b)
    assert ta.index("cryptographic hash") < ta.index("output length of SHA-256")
    assert tb.index("output length of SHA-256") < tb.index("cryptographic hash")


def test_margins_are_configurable(make):
    for mm in (15, 35):
        _, pdf = make(options=RenderOptions(margin_mm=mm))
        with pymupdf.open(stream=pdf, filetype="pdf") as d:
            assert abs(min(b[0] for b in d[0].get_text("blocks")) - mm * 72 / 25.4) < 2


def test_logo(make):
    buffer = io.BytesIO()
    Image.new("RGB", (80, 80), "navy").save(buffer, "PNG")
    _, pdf = make(one_question(descriptive(), logo_base64=base64.b64encode(buffer.getvalue()).decode()))
    with pymupdf.open(stream=pdf, filetype="pdf") as d:
        assert d[0].get_images()
    with pytest.raises(InvalidPaperData):
        make(one_question(descriptive(), logo_base64="bm90IGFuIGltYWdl"))


def _broken(change):
    data = raw()
    change(data)
    return data


@pytest.mark.parametrize("change", [
    lambda d: d.pop("paper_id"),
    lambda d: d.update(paper_id="../../etc/passwd"),
    lambda d: d.update(sections=[]),
    lambda d: d.update(maximum_marks=999),
    lambda d: d.update(unexpected="x"),
    lambda d: d["sections"][0]["questions"][0].update(options=[]),
    lambda d: d["sections"][0]["questions"][0].update(correct_option_ids=["nope"]),
    lambda d: d["sections"][0]["questions"][1].update(question_id="Q101"),
    lambda d: d["sections"][0]["questions"][0].update(marks=-1),
    lambda d: d["sections"][0]["questions"][0].update(type="essay"),
])
def test_invalid_paper_data(change):
    with pytest.raises(InvalidPaperData) as error:
        parse_payload(_broken(change))
    assert "Collision resistance concerns" not in str(error.value)


def test_clipped_text_is_detected():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((page.rect.width - 10, 100), "this runs off the page")
        with pytest.raises(IntegrityFailure):
            check_bounds(doc)
