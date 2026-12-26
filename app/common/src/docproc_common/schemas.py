import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from docproc_common.models import JobStatus

ALLOWED_CONTENT_TYPES = {
    "text/plain",
    "text/markdown",
    "application/json",
}


class JobCreateRequest(BaseModel):
    document_name: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    content_type: str = Field(default="text/plain", max_length=128)
    max_attempts: int | None = Field(default=None, ge=1, le=10)

    @field_validator("document_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("document_name must not be blank")
        return cleaned

    @field_validator("content_type")
    @classmethod
    def validate_content_type(cls, value: str) -> str:
        if value not in ALLOWED_CONTENT_TYPES:
            raise ValueError(f"content_type must be one of: {', '.join(sorted(ALLOWED_CONTENT_TYPES))}")
        return value


class JobResponse(BaseModel):
    id: uuid.UUID
    status: JobStatus
    document_name: str
    content_type: str
    content_sha256: str
    attempts: int
    max_attempts: int
    result: dict[str, Any] | None
    error_message: str | None
    processing_duration_ms: int | None
    request_id: str | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int


class ErrorResponse(BaseModel):
    error: str
    detail: str
    request_id: str


class HealthResponse(BaseModel):
    status: str


class ReadyResponse(BaseModel):
    status: str
    checks: dict[str, str]
