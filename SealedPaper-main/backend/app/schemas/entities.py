"""Schemas for every entity."""

import json
from typing import Annotated, ClassVar
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, EmailStr, Field, StringConstraints

from app.models import enums as e
from app.schemas.common import InputModel, OutputModel, TimestampedOut, UpdateModel


def _str(max_length: int, min_length: int = 1, pattern: str | None = None):
    return Annotated[
        str, StringConstraints(min_length=min_length, max_length=max_length, pattern=pattern)
    ]


def _bounded_json(value: dict) -> dict:
    text = json.dumps(value)
    if len(text) > 20_000:
        raise ValueError("JSON object is larger than 20000 characters")
    if "\\u0000" in text:
        raise ValueError("NUL characters are not allowed")
    return value


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("NUL characters are not allowed")
    return value


Code = _str(32, pattern=r"^[A-Za-z0-9_-]+$")
Name = _str(200)
ShortName = _str(100)
Description = _str(500, min_length=0)
JsonObject = Annotated[dict, AfterValidator(_bounded_json)]
Content = Annotated[_str(50_000), AfterValidator(_no_nul)]


# Roles
class RoleCreate(InputModel):
    name: _str(64, pattern=r"^[A-Za-z0-9_-]+$")
    description: Description | None = None
    status: e.RecordStatus = e.RecordStatus.ACTIVE


class RoleUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("description",)
    name: _str(64, pattern=r"^[A-Za-z0-9_-]+$") | None = None
    description: Description | None = None
    status: e.RecordStatus | None = None


class RoleOut(TimestampedOut):
    role_id: UUID
    name: str
    description: str | None
    status: e.RecordStatus


# Users
class UserCreate(InputModel):
    username: _str(64, 3, r"^[A-Za-z0-9._-]+$")
    email: EmailStr
    full_name: Name
    role_id: UUID
    centre_id: UUID | None = None
    status: e.RecordStatus = e.RecordStatus.ACTIVE


class UserUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("centre_id",)
    username: _str(64, 3, r"^[A-Za-z0-9._-]+$") | None = None
    email: EmailStr | None = None
    full_name: Name | None = None
    role_id: UUID | None = None
    centre_id: UUID | None = None
    status: e.RecordStatus | None = None


class UserOut(TimestampedOut):
    user_id: UUID
    username: str
    email: str
    full_name: str
    role_id: UUID
    centre_id: UUID | None
    status: e.RecordStatus


# Examination centres
class CentreCreate(InputModel):
    code: Code
    name: Name
    city: ShortName
    address: Description | None = None
    capacity: int = Field(0, ge=0, le=1_000_000)
    status: e.RecordStatus = e.RecordStatus.ACTIVE


class CentreUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("address",)
    code: Code | None = None
    name: Name | None = None
    city: ShortName | None = None
    address: Description | None = None
    capacity: int | None = Field(None, ge=0, le=1_000_000)
    status: e.RecordStatus | None = None


class CentreOut(TimestampedOut):
    centre_id: UUID
    code: str
    name: str
    city: str
    address: str | None
    capacity: int
    status: e.RecordStatus


# Exams
class ExamCreate(InputModel):
    code: Code
    title: Name
    subject: ShortName
    scheduled_at: AwareDatetime | None = None
    duration_minutes: int = Field(gt=0, le=1440)
    created_by_user_id: UUID | None = None
    status: e.ExamStatus = e.ExamStatus.DRAFT


class ExamUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("scheduled_at",)
    code: Code | None = None
    title: Name | None = None
    subject: ShortName | None = None
    scheduled_at: AwareDatetime | None = None
    duration_minutes: int | None = Field(None, gt=0, le=1440)
    status: e.ExamStatus | None = None


class ExamOut(TimestampedOut):
    exam_id: UUID
    code: str
    title: str
    subject: str
    scheduled_at: AwareDatetime | None
    duration_minutes: int
    created_by_user_id: UUID | None
    status: e.ExamStatus


# Question banks
class QuestionBankCreate(InputModel):
    name: Name
    subject: ShortName
    description: Description | None = None
    exam_id: UUID | None = None
    status: e.RecordStatus = e.RecordStatus.ACTIVE


class QuestionBankUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("description", "exam_id")
    name: Name | None = None
    subject: ShortName | None = None
    description: Description | None = None
    exam_id: UUID | None = None
    status: e.RecordStatus | None = None


class QuestionBankOut(TimestampedOut):
    question_bank_id: UUID
    name: str
    subject: str
    description: str | None
    exam_id: UUID | None
    status: e.RecordStatus


# Questions
class QuestionCreate(InputModel):
    question_bank_id: UUID
    content: Content
    marks: int = Field(1, gt=0, le=1000)
    difficulty: _str(32) | None = None
    metadata: JsonObject = Field(default_factory=dict)
    status: e.QuestionStatus = e.QuestionStatus.DRAFT


class QuestionUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("difficulty",)
    content: Content | None = None
    marks: int | None = Field(None, gt=0, le=1000)
    difficulty: _str(32) | None = None
    metadata: JsonObject | None = None
    status: e.QuestionStatus | None = None


class QuestionOut(TimestampedOut):
    question_id: UUID
    question_bank_id: UUID
    content: str
    marks: int
    difficulty: str | None
    metadata: dict = Field(validation_alias="extra")
    status: e.QuestionStatus


# Generated papers
class PaperCreate(InputModel):
    exam_id: UUID
    generation_id: UUID | None = None
    variant_code: Code
    generated_by_user_id: UUID | None = None
    content_hash: _str(128) | None = None
    storage_ref: _str(500) | None = None
    metadata: JsonObject = Field(default_factory=dict)
    question_ids: list[UUID] = Field(default_factory=list, max_length=500)
    status: e.PaperStatus = e.PaperStatus.PENDING


class PaperUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("content_hash", "storage_ref")
    content_hash: _str(128) | None = None
    storage_ref: _str(500) | None = None
    metadata: JsonObject | None = None
    status: e.PaperStatus | None = None


class PaperOut(TimestampedOut):
    paper_id: UUID
    generation_id: UUID
    exam_id: UUID
    variant_code: str
    generated_by_user_id: UUID | None
    content_hash: str | None
    storage_ref: str | None
    metadata: dict = Field(validation_alias="extra")
    question_ids: list[UUID]
    status: e.PaperStatus


# Distributions
class DistributionCreate(InputModel):
    paper_id: UUID
    centre_id: UUID
    distributed_by_user_id: UUID | None = None
    status: e.DistributionStatus = e.DistributionStatus.PENDING


class DistributionUpdate(UpdateModel):
    nullable: ClassVar[tuple[str, ...]] = ("dispatched_at", "delivered_at")
    dispatched_at: AwareDatetime | None = None
    delivered_at: AwareDatetime | None = None
    status: e.DistributionStatus | None = None


class DistributionOut(TimestampedOut):
    distribution_id: UUID
    paper_id: UUID
    centre_id: UUID
    distributed_by_user_id: UUID | None
    dispatched_at: AwareDatetime | None
    delivered_at: AwareDatetime | None
    status: e.DistributionStatus


# Security events
class SecurityEventCreate(InputModel):
    event_type: _str(100, pattern=r"^[a-z0-9_.]+$")
    severity: e.Severity = e.Severity.INFO
    source: ShortName
    description: _str(1000)
    occurred_at: AwareDatetime | None = None
    user_id: UUID | None = None
    centre_id: UUID | None = None
    exam_id: UUID | None = None
    paper_id: UUID | None = None
    distribution_id: UUID | None = None
    details: JsonObject = Field(default_factory=dict)


class SecurityEventUpdate(UpdateModel):
    status: e.SecurityEventStatus | None = None


class SecurityEventOut(TimestampedOut):
    event_id: UUID
    event_type: str
    severity: e.Severity
    status: e.SecurityEventStatus
    source: str
    description: str
    occurred_at: AwareDatetime
    user_id: UUID | None
    centre_id: UUID | None
    exam_id: UUID | None
    paper_id: UUID | None
    distribution_id: UUID | None
    details: dict


# Audit logs (read only)
class AuditLogOut(OutputModel):
    audit_id: UUID
    action: str
    entity_type: str
    entity_id: UUID | None
    actor_user_id: UUID | None
    request_id: str | None
    details: dict
    created_at: AwareDatetime
