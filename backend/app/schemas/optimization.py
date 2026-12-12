from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai.schemas.optimization import (
    OperationType,
    OptimizationEvidenceRef,
    RecommendationCategory,
    RecommendationPriority,
    ResumeDocumentData,
    ReviewStatus,
    ValidationStatus,
)


class OptimizationGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool
    allow_fallback: bool = False
    focus_note: str | None = Field(default=None, max_length=300)


class RecommendationReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["accept", "reject", "edit", "reset"]
    user_edited_content: str | None = Field(default=None, max_length=2500)
    expected_revision: int | None = Field(default=None, ge=1)


class RecommendationRegenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool
    allow_fallback: bool = False
    instruction: str | None = Field(default=None, max_length=300)
    expected_revision: int | None = Field(default=None, ge=1)


class SaveResumeVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_name: str = Field(min_length=2, max_length=160)
    expected_revision: int | None = Field(default=None, ge=1)

    @field_validator("version_name")
    @classmethod
    def _trim_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Version name must be at least 2 characters.")
        return trimmed


class OptimizationRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    optimization_session_id: UUID
    category: RecommendationCategory
    priority: RecommendationPriority
    target_section_id: str
    target_entry_id: str | None = None
    operation_type: OperationType
    original_content: str | None = None
    suggested_content: str
    rationale: str
    candidate_evidence_references: list[OptimizationEvidenceRef] = Field(default_factory=list)
    job_requirement_references: list[str] = Field(default_factory=list)
    factual_claims: list[str] = Field(default_factory=list)
    validation_status: ValidationStatus
    validation_warnings: list[str] = Field(default_factory=list)
    review_status: ReviewStatus
    user_edited_content: str | None = None
    created_at: datetime
    updated_at: datetime


class ScoreSnapshotPayload(BaseModel):
    overall_rolefit_score: float | None = None
    scoring_version: str
    skills_score: float | None = None
    experience_score: float | None = None
    keyword_score: float | None = None
    ats_readability_score: float | None = None
    ats_is_provisional: bool = False
    effective_weights: dict[str, float] = Field(default_factory=dict)
    matched_count: int = 0
    partial_count: int = 0
    underrepresented_count: int = 0
    not_evidenced_count: int = 0
    note: str | None = None


class ScoreComparisonResponse(BaseModel):
    optimization_session_id: UUID
    revision: int
    baseline: ScoreSnapshotPayload
    draft: ScoreSnapshotPayload
    score_delta: float | None = None
    component_deltas: dict[str, float | None] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class OptimizationSessionResponse(BaseModel):
    id: UUID
    analysis_id: UUID
    resume_id: UUID
    candidate_profile_id: UUID
    target_role: str
    company_name: str | None = None
    resume_display_name: str
    profile_changed_since_analysis: bool = False
    source_fingerprint: str
    baseline_document: ResumeDocumentData
    current_document: ResumeDocumentData
    schema_version: str
    generation_status: str
    review_status: str
    provider: str
    model: str
    prompt_version: str
    baseline_score_snapshot: ScoreSnapshotPayload
    comparison_score_snapshot: ScoreComparisonResponse | None = None
    revision: int
    warnings: list[str] = Field(default_factory=list)
    recommendations: list[OptimizationRecommendationResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class OptimizationSessionSummaryResponse(BaseModel):
    id: UUID
    analysis_id: UUID
    resume_id: UUID
    target_role: str
    company_name: str | None = None
    resume_display_name: str
    generation_status: str
    review_status: str
    revision: int
    recommendation_count: int
    accepted_count: int
    baseline_overall_score: float | None = None
    draft_overall_score: float | None = None
    created_at: datetime
    updated_at: datetime


class OptimizationSessionListResponse(BaseModel):
    items: list[OptimizationSessionSummaryResponse]
    total: int
    limit: int
    offset: int


class OptimizationDraftResponse(BaseModel):
    optimization_session_id: UUID
    revision: int
    accepted_count: int
    baseline_document: ResumeDocumentData
    current_document: ResumeDocumentData
    warnings: list[str] = Field(default_factory=list)


class ResumeVersionResponse(BaseModel):
    id: UUID
    resume_id: UUID
    optimization_session_id: UUID | None = None
    analysis_id: UUID | None = None
    version_name: str
    version_number: int
    document_data: ResumeDocumentData
    schema_version: str
    score_snapshot: ScoreSnapshotPayload | None = None
    accepted_recommendation_ids: list[str] = Field(default_factory=list)
    resume_display_name: str | None = None
    target_role: str | None = None
    company_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ResumeVersionSummaryResponse(BaseModel):
    id: UUID
    resume_id: UUID
    optimization_session_id: UUID | None = None
    analysis_id: UUID | None = None
    version_name: str
    version_number: int
    overall_score: float | None = None
    accepted_count: int
    resume_display_name: str | None = None
    target_role: str | None = None
    company_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ResumeVersionListResponse(BaseModel):
    items: list[ResumeVersionSummaryResponse]
    total: int
    limit: int
    offset: int
