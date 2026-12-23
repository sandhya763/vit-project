"""Input contract (engine output) and API response models.

`PaperPayload` contains answers. `PublicPaper`, the only type the student-paper
renderer accepts, has no field that can hold an answer or explanation.
"""
import datetime as dt
from enum import Enum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,99}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuestionType(str, Enum):
    MCQ = "mcq"
    MSQ = "msq"
    TRUE_FALSE = "true_false"
    SHORT = "short_answer"
    DESCRIPTIVE = "descriptive"


class Option(Strict):
    option_id: Identifier
    text: Text


class PublicQuestion(Strict):
    question_id: Identifier
    type: QuestionType
    text: Text
    marks: float = Field(gt=0, le=1000)
    options: list[Option] = Field(default_factory=list, max_length=10)
    answer_lines: int | None = Field(None, ge=0, le=200)


class Question(PublicQuestion):
    correct_option_ids: list[Identifier] = Field(default_factory=list)
    correct_boolean: bool | None = None
    answer_text: Text | None = None
    explanation: Text | None = None

    @model_validator(mode="after")
    def check_shape(self):
        ids = [o.option_id for o in self.options]
        q = f"question {self.question_id}"
        if self.type in (QuestionType.MCQ, QuestionType.MSQ):
            if len(ids) < 2 or len(set(ids)) != len(ids):
                raise ValueError(f"{q}: needs at least 2 options with unique option_id")
            if not set(self.correct_option_ids) <= set(ids):
                raise ValueError(f"{q}: correct_option_ids refers to an unknown option")
            if self.type == QuestionType.MCQ and len(self.correct_option_ids) > 1:
                raise ValueError(f"{q}: MCQ allows only one correct option")
        elif ids or self.correct_option_ids:
            raise ValueError(f"{q}: options are only valid for mcq/msq")
        if self.type != QuestionType.TRUE_FALSE and self.correct_boolean is not None:
            raise ValueError(f"{q}: correct_boolean is only valid for true_false")
        return self

    def has_answer(self) -> bool:
        if self.type in (QuestionType.MCQ, QuestionType.MSQ):
            return bool(self.correct_option_ids)
        if self.type == QuestionType.TRUE_FALSE:
            return self.correct_boolean is not None
        return bool(self.answer_text)


class SectionBase(Strict):
    heading: Line
    instructions: Text | None = None
    answer_any: int | None = Field(None, ge=1)


class PublicSection(SectionBase):
    questions: list[PublicQuestion]


class Section(SectionBase):
    questions: list[Question] = Field(min_length=1, max_length=300)

    @model_validator(mode="after")
    def check_choice(self):
        if self.answer_any is not None:
            if self.answer_any > len(self.questions) or len({q.marks for q in self.questions}) != 1:
                raise ValueError(f"{self.heading}: answer_any needs enough questions of equal marks")
        return self

    def marks(self) -> float:
        if self.answer_any:
            return self.answer_any * self.questions[0].marks
        return sum(q.marks for q in self.questions)


class PaperHeader(Strict):
    exam_id: Identifier
    question_bank_id: Identifier
    paper_id: Identifier
    generation_id: Identifier
    variant_id: Identifier
    institution_id: Identifier | None = None
    institution_name: Line
    logo_base64: str | None = Field(None, max_length=2_000_000)
    exam_title: Line
    exam_date: dt.date
    subject_name: Line
    duration_minutes: int = Field(gt=0, le=1440)
    maximum_marks: float = Field(gt=0, le=100_000)
    instructions: list[Text] = Field(default_factory=list, max_length=40)


class PublicPaper(PaperHeader):
    sections: list[PublicSection]


class PaperPayload(PaperHeader):
    sections: list[Section] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def check_totals(self):
        ids = [q.question_id for s in self.sections for q in s.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("question_id values must be unique within a paper")
        total = sum(s.marks() for s in self.sections)
        if abs(total - self.maximum_marks) > 1e-6:
            raise ValueError(f"maximum_marks is {self.maximum_marks:g} but questions total {total:g}")
        return self

    def to_public(self) -> PublicPaper:
        """Allow-list copy: only fields declared on the public types survive."""
        data = self.model_dump(include=set(PaperHeader.model_fields))
        sections = [
            PublicSection(
                heading=s.heading, instructions=s.instructions, answer_any=s.answer_any,
                questions=[PublicQuestion(**q.model_dump(include=set(PublicQuestion.model_fields)))
                           for q in s.questions],
            )
            for s in self.sections
        ]
        return PublicPaper(**data, sections=sections)


# --- API models -------------------------------------------------------------

class RenderOptions(Strict):
    margin_mm: float | None = Field(None, ge=15, le=40)
    answer_space: bool = True
    short_answer_lines: int = Field(3, ge=0, le=60)
    descriptive_lines: int = Field(10, ge=0, le=200)


class GenerateRequest(Strict):
    paper_id: Identifier
    generation_id: Identifier
    variant_id: Identifier
    options: RenderOptions = Field(default_factory=RenderOptions)
    proof_manifest: dict[str, Any] | None = None


class DocumentMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    kind: str
    paper_id: str
    generation_id: str
    exam_id: str
    question_bank_id: str
    variant_id: str
    document_hash: str
    creation_timestamp: dt.datetime
    document_version: int
    content_hash: str
    linked_paper_document_id: str | None
    proof_manifest_hash: str | None
    page_count: int
    size_bytes: int
    created_by: str


class VerifyResult(BaseModel):
    document_id: str
    valid: bool
    expected_hash: str
    actual_hash: str | None
    source: str  # "stored" or "uploaded"


class LogEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: dt.datetime
    actor: str
    action: str
    outcome: str
    document_id: str | None
    paper_id: str | None
    detail: str | None


class HistoryResponse(BaseModel):
    documents: list[DocumentMetadata]
    events: list[LogEntry]
