from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from app.ai.schemas.job_analysis import JobRequirementsData, RequirementMatchResult

AnalysisStatus = Literal["completed", "completed_with_warnings", "failed"]


class AnalysisCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: UUID
    role_title: str
    company_name: str | None = None
    location: str | None = None
    job_description: str
    consent_external_ai: bool = False
    allow_fallback: bool = False

    @field_validator("role_title")
    @classmethod
    def validate_role_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2 or len(cleaned) > 200 or "\x00" in cleaned:
            raise ValueError("Role title must be between 2 and 200 characters.")
        return cleaned

    @field_validator("company_name", "location")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 200 or "\x00" in cleaned:
            raise ValueError("Field must be 200 characters or fewer.")
        return cleaned

    @field_validator("job_description")
    @classmethod
    def validate_job_description(cls, value: str) -> str:
        cleaned = value.replace("\x00", "").strip()
        if len(cleaned) < 40:
            raise ValueError("Job description must be at least 40 characters.")
        if len(cleaned) > 32_000:
            raise ValueError("Job description exceeds the 32,000 character limit.")
        return cleaned


class TargetJobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role_title: str
    company_name: str | None = None
    location: str | None = None


class AnalysisResponse(BaseModel):
    id: UUID
    resume_id: UUID
    resume_display_name: str
    candidate_profile_id: UUID
    target_job: TargetJobSummary
    analysis_status: AnalysisStatus
    matching_version: str
    scoring_version: str
    overall_score: float | None = None
    interpretation: str
    component_scores: dict[str, float | None]
    default_weights: dict[str, float]
    effective_weights: dict[str, float]
    assessment_coverage: dict[str, Any]
    requirements: JobRequirementsData
    match_results: list[RequirementMatchResult]
    gap_analysis: dict[str, Any]
    improvement_opportunities: list[dict[str, Any]]
    warnings: list[str]
    created_at: datetime
    updated_at: datetime


class AnalysisSummaryItem(BaseModel):
    id: UUID
    resume_id: UUID
    resume_display_name: str
    role_title: str
    company_name: str | None = None
    analysis_status: AnalysisStatus
    overall_score: float | None = None
    interpretation: str
    created_at: datetime


class AnalysisListResponse(BaseModel):
    items: list[AnalysisSummaryItem]
    total: int
    limit: int
    offset: int


class AnalysisDeleteResponse(BaseModel):
    id: UUID
    deleted: bool = True
