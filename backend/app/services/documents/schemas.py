import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai.schemas.optimization import DEFAULT_SECTION_ORDER, ResumeDocumentData

TemplateId = Literal["classic", "modern", "graduate"]
PageSize = Literal["a4", "letter"]
FontFamily = Literal["helvetica", "times", "calibri", "georgia"]
OutputFormat = Literal["pdf", "docx"]

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class MarginsPt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    top: float = Field(default=44.0, ge=32.0, le=72.0)
    bottom: float = Field(default=44.0, ge=32.0, le=72.0)
    left: float = Field(default=48.0, ge=32.0, le=72.0)
    right: float = Field(default=48.0, ge=32.0, le=72.0)


class FormattingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_size: PageSize = "a4"
    font_family: FontFamily = "helvetica"
    body_font_size: float = Field(default=10.5, ge=9.0, le=12.0)
    heading_font_size: float = Field(default=12.5, ge=10.5, le=16.0)
    accent_color: str = "#0B2545"
    margins: MarginsPt = Field(default_factory=MarginsPt)
    section_spacing_pt: float = Field(default=10.0, ge=6.0, le=20.0)
    line_spacing: float = Field(default=1.2, ge=1.05, le=1.5)
    show_page_numbers: bool = False
    hidden_sections: list[str] = Field(default_factory=list, max_length=15)

    @field_validator("accent_color")
    @classmethod
    def _validate_hex(cls, value: str) -> str:
        trimmed = value.strip()
        if not _HEX_COLOR_RE.match(trimmed):
            raise ValueError("accent_color must be a 6-digit hex color such as #0B2545.")
        return trimmed.upper()


class TemplateMetadata(BaseModel):
    template_id: TemplateId
    template_name: str
    template_version: str
    description: str
    recommended_use: str
    supported_page_sizes: list[PageSize]
    supported_font_families: list[FontFamily]
    default_font_size: float
    default_heading_size: float
    default_accent_color: str
    default_margins: MarginsPt
    default_section_spacing: float
    default_line_spacing: float
    recommended_section_order: list[str]
    supported_customizations: list[str]


class TemplateListResponse(BaseModel):
    items: list[TemplateMetadata]


class ResumeDesignResponse(BaseModel):
    id: UUID
    resume_version_id: UUID
    template_id: TemplateId
    template_version: str
    formatting_settings: FormattingSettings
    section_order: list[str]
    revision: int
    created_at: datetime
    updated_at: datetime


class ResumeDesignUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: TemplateId
    formatting_settings: FormattingSettings
    section_order: list[str] = Field(
        default_factory=lambda: list(DEFAULT_SECTION_ORDER), max_length=20
    )
    expected_revision: int | None = Field(default=None, ge=1)


class ResumeVersionCreateFromBuilderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_name: str = Field(min_length=2, max_length=160)
    document_data: ResumeDocumentData

    @field_validator("version_name")
    @classmethod
    def _trim_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Version name must be at least 2 characters.")
        return trimmed


class DocumentExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    output_format: OutputFormat = "pdf"
    template_id: TemplateId | None = None
    formatting_settings: FormattingSettings | None = None
    section_order: list[str] | None = Field(default=None, max_length=20)
    document_data_override: ResumeDocumentData | None = None


class DocumentValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    extracted_char_count: int = 0
    extracted_word_count: int = 0
    page_count: int | None = None
    preserved_sections: list[str] = Field(default_factory=list)
    missing_expected_terms: list[str] = Field(default_factory=list)


class ReadabilityCheckItem(BaseModel):
    check: str
    passed: bool
    points: int


class ReadabilityReport(BaseModel):
    output_format: OutputFormat
    scoring_version: str
    ats_readability_score: float
    machine_readable_text: bool
    recognized_headings: list[str] = Field(default_factory=list)
    content_preservation_passed: bool
    page_count: int | None = None
    checks: list[ReadabilityCheckItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "This assessment measures selected document-readability characteristics. "
        "It does not guarantee acceptance by a particular employer's ATS."
    )


class ResumeExportMetadataResponse(BaseModel):
    id: UUID
    resume_version_id: UUID
    resume_design_id: UUID | None = None
    template_id: TemplateId
    template_version: str
    output_format: OutputFormat
    renderer_version: str
    file_checksum: str
    file_size: int
    page_count: int | None = None
    validation_status: str
    validation_result: DocumentValidationResult
    readability_report: ReadabilityReport
    created_at: datetime


class ResumeExportListResponse(BaseModel):
    items: list[ResumeExportMetadataResponse]
    total: int
