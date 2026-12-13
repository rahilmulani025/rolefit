from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvaluationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool
    allow_fallback: bool = False
    force_reevaluation: bool = False


class EvaluationRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool = True
    allow_fallback: bool = False


class CriterionScoreItem(BaseModel):
    criterion_id: str
    label: str
    rating: int
    original_weight: int
    effective_weight: float
    applicable: bool
    explanation: str
    evidence_references: list[str] = Field(default_factory=list)


class ConceptAssessmentItem(BaseModel):
    concept: str
    status: Literal["demonstrated", "missing", "incorrect", "alternative_valid"]
    explanation: str
    evidence_excerpt: str | None = None


class AnswerEvaluationResponse(BaseModel):
    id: UUID
    evaluation_run_id: UUID
    session_id: UUID
    question_id: UUID
    sequence_number: int
    question_text: str
    category: str
    difficulty: str
    is_followup: bool
    answer_status: str
    submitted_answer: str
    rubric_id: str
    rubric_version: str
    criterion_assessments: list[CriterionScoreItem] = Field(default_factory=list)
    concept_assessments: list[ConceptAssessmentItem] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    improvement_areas: list[str] = Field(default_factory=list)
    feedback: str
    suggested_answer: str
    study_topics: list[str] = Field(default_factory=list)
    assessment_limitations: list[str] = Field(default_factory=list)
    weighted_score: float | None = None
    status: str
    error_message: str | None = None


class CategoryScoreSummary(BaseModel):
    category: str
    total_primary: int
    submitted: int
    evaluated: int
    skipped: int
    mean_score: float | None = None
    answer_coverage_pct: float
    evaluation_coverage_pct: float


class PreparationPlanItem(BaseModel):
    topic: str
    priority: Literal["high", "medium", "low"]
    reason: str
    related_question_ids: list[str] = Field(default_factory=list)
    concepts_to_revise: list[str] = Field(default_factory=list)
    suggested_activity: str
    estimated_study_minutes: int | None = None


class PerformanceReportResponse(BaseModel):
    id: UUID
    session_id: UUID
    evaluation_run_id: UUID
    target_role: str
    company: str | None = None
    context_type: str
    interview_type: str
    difficulty: str
    report_version: int
    scoring_methodology_version: str
    primary_answer_quality: float | None = None
    primary_answer_coverage: float
    primary_coverage_adjusted_score: float | None = None
    followup_answer_quality: float | None = None
    category_scores: list[CategoryScoreSummary] = Field(default_factory=list)
    completion_statistics: dict = Field(default_factory=dict)
    evaluation_coverage: dict = Field(default_factory=dict)
    strengths: list[str] = Field(default_factory=list)
    improvement_areas: list[str] = Field(default_factory=list)
    preparation_plan: list[PreparationPlanItem] = Field(default_factory=list)
    assessment_limitations: list[str] = Field(default_factory=list)
    answers: list[AnswerEvaluationResponse] = Field(default_factory=list)
    created_at: datetime


class EvaluationRunResponse(BaseModel):
    id: UUID
    session_id: UUID
    evaluation_version: int
    rubric_version: str
    scoring_methodology_version: str
    prompt_version: str
    provider: str
    model: str
    status: str
    total_eligible_answers: int
    evaluated_answer_count: int
    failed_answer_count: int
    revision: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    report: PerformanceReportResponse | None = None


class PerformanceReportSummaryItem(BaseModel):
    id: UUID
    session_id: UUID
    evaluation_run_id: UUID
    target_role: str
    company: str | None = None
    interview_type: str
    difficulty: str
    report_version: int
    primary_answer_quality: float | None = None
    primary_answer_coverage: float
    primary_coverage_adjusted_score: float | None = None
    followup_answer_quality: float | None = None
    evaluation_status: str
    created_at: datetime


class PerformanceReportListResponse(BaseModel):
    items: list[PerformanceReportSummaryItem]
    total: int
    limit: int
    offset: int


class PerformanceOverviewResponse(BaseModel):
    evaluated_interviews_count: int
    completed_interviews_count: int = 0
    successfully_evaluated_count: int = 0
    partially_evaluated_count: int = 0
    failed_evaluations_count: int = 0
    awaiting_evaluation_count: int = 0
    average_primary_answer_quality: float | None = None
    average_primary_answer_coverage: float | None = None
    latest_report: PerformanceReportSummaryItem | None = None
    category_averages: list[dict] = Field(default_factory=list)
    top_study_topics: list[dict] = Field(default_factory=list)
    chronological_points: list[PerformanceReportSummaryItem] = Field(default_factory=list)
