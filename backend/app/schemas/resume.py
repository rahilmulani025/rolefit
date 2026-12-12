from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProcessingStatus = Literal[
    "uploaded",
    "processing",
    "completed",
    "completed_with_warnings",
    "failed",
]

ExtractionMethod = Literal["pymupdf", "python_docx"]

SectionType = Literal[
    "contact_information",
    "professional_summary",
    "career_objective",
    "technical_skills",
    "soft_skills",
    "education",
    "work_experience",
    "internships",
    "projects",
    "certifications",
    "achievements",
    "publications",
    "languages",
    "interests",
    "additional_information",
    "unclassified",
]


class ExtractionWarning(BaseModel):
    code: str
    message: str
    page: int | None = None


class DetectedSection(BaseModel):
    section_type: SectionType
    heading: str | None = None
    content: str
    page_start: int | None = None
    page_end: int | None = None
    paragraph_start: int | None = None
    paragraph_end: int | None = None
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    confidence: float = Field(ge=0.0, le=1.0)


class ExtractionMetadata(BaseModel):
    page_count: int | None = None
    empty_pages: list[int] = Field(default_factory=list)
    paragraph_count: int | None = None
    table_count: int | None = None
    char_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    is_image_only: bool = False


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_filename: str
    display_name: str
    content_type: str
    file_size: int
    checksum: str
    processing_status: ProcessingStatus
    processing_error: str | None = None
    created_at: datetime
    updated_at: datetime


class ResumeListResponse(BaseModel):
    items: list[ResumeResponse]
    total: int
    limit: int
    offset: int


class ResumeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed or len(trimmed) > 150 or "\x00" in trimmed:
            raise ValueError("Display name must be between 1 and 150 characters")
        return trimmed


class ResumeExtractionResponse(BaseModel):
    resume_id: UUID
    processing_status: ProcessingStatus
    document_metadata: ExtractionMetadata
    extraction_method: ExtractionMethod
    parser_version: str
    raw_text: str
    normalized_text: str
    detected_sections: list[DetectedSection]
    warnings: list[ExtractionWarning]
    created_at: datetime
    updated_at: datetime


class ResumeDownloadResponse(BaseModel):
    resume_id: UUID
    filename: str
    content_type: str
    signed_url: str
    expires_in: int


class ResumeDeleteResponse(BaseModel):
    id: UUID
    deleted: bool = True
