"""Standard request base classes and response envelopes."""

from datetime import datetime
from typing import ClassVar, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.utils.context import get_request_id
from app.utils.time import utcnow

T = TypeVar("T")


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UpdateModel(InputModel):
    """PATCH body: omitted fields are unchanged; null is allowed only for `nullable` fields."""

    nullable: ClassVar[tuple[str, ...]] = ()

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        bad = sorted(
            f for f in self.model_fields_set
            if getattr(self, f) is None and f not in self.nullable
        )
        if bad:
            raise ValueError(f"fields cannot be null: {', '.join(bad)}")
        return self


class OutputModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TimestampedOut(OutputModel):
    created_at: datetime
    updated_at: datetime


class Meta(BaseModel):
    request_id: str | None = Field(default_factory=get_request_id)
    timestamp: datetime = Field(default_factory=utcnow)


class PageMeta(Meta):
    total: int
    limit: int
    offset: int


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T
    meta: Meta = Field(default_factory=Meta)


class PageResponse(BaseModel, Generic[T]):
    success: bool = True
    data: list[T]
    meta: PageMeta


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list | dict | None = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorBody
    meta: Meta
