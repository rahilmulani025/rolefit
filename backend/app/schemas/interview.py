from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas.interview import (
    AnswerInputMode,
    AnswerStatus,
    ContextType,
    DifficultyLevel,
    InterviewType,
    PracticeMode,
    QuestionCategory,
    SessionStatus,
    VoicePreferences,
)


class AnswerInputMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore")

    transcription_provider: str | None = Field(default=None, max_length=32)
    transcription_model: str | None = Field(default=None, max_length=128)
    audio_duration_seconds: float | None = Field(default=None, ge=0.0, le=600.0)
    transcript_edited: bool = False


class AdaptiveDecisionSummary(BaseModel):
    id: UUID
    triggering_answer_id: UUID
    policy_version: str
    recent_average_score: float | None = None
    previous_difficulty: str
    new_difficulty: str
    reason_code: str
    affected_question_id: UUID | None = None
    application_status: str
    created_at: datetime


class PublicInterviewQuestionResponse(BaseModel):
    """Public question payload exposed to the interview UI (excludes hidden evaluation metadata)."""

    id: UUID
    session_id: UUID
    sequence_number: int
    question_text: str
    category: QuestionCategory
    difficulty: str
    topic: str
    parent_question_id: UUID | None = None
    is_followup: bool
    estimated_answer_duration_seconds: int = 180
    answer_text: str = ""
    answer_status: AnswerStatus = "unanswered"
    input_mode: AnswerInputMode = "typed"
    input_metadata: AnswerInputMetadata = Field(default_factory=AnswerInputMetadata)
    answer_revision: int = 1
    submitted_at: datetime | None = None
    created_at: datetime


class InterviewSessionSummaryResponse(BaseModel):
    id: UUID
    context_type: ContextType
    target_role: str
    company: str | None = None
    interview_type: InterviewType
    difficulty: DifficultyLevel
    practice_mode: PracticeMode
    status: SessionStatus
    primary_question_count: int
    followup_count: int
    answered_count: int
    skipped_count: int
    estimated_duration_minutes: int
    active_duration_seconds: int
    revision: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class InterviewSessionDetailResponse(InterviewSessionSummaryResponse):
    candidate_profile_id: UUID | None = None
    analysis_id: UUID | None = None
    resume_version_id: UUID | None = None
    focus_topic: str | None = None
    current_difficulty: str = "intermediate"
    adaptive_followups_enabled: bool
    max_followups: int
    voice_preferences: VoicePreferences = Field(default_factory=VoicePreferences)
    current_question_id: UUID | None = None
    warnings: list[str] = Field(default_factory=list)
    adaptive_decisions: list[AdaptiveDecisionSummary] = Field(default_factory=list)
    questions: list[PublicInterviewQuestionResponse] = Field(default_factory=list)


class InterviewSessionListResponse(BaseModel):
    items: list[InterviewSessionSummaryResponse]
    total: int
    limit: int
    offset: int


class InterviewAnswerSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_text: str = Field(max_length=12000)
    expected_revision: int | None = Field(default=None, ge=1)
    input_mode: AnswerInputMode | None = None
    input_metadata: AnswerInputMetadata | None = None


class InterviewAnswerSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_text: str = Field(min_length=1, max_length=12000)
    expected_revision: int | None = Field(default=None, ge=1)
    input_mode: AnswerInputMode | None = None
    input_metadata: AnswerInputMetadata | None = None


class InterviewFollowupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool = True
    allow_fallback: bool = False


class InterviewCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_early_completion: bool = False


class InterviewCompletionSummaryResponse(BaseModel):
    session_id: UUID
    target_role: str
    company: str | None = None
    context_type: ContextType
    interview_type: InterviewType
    difficulty: DifficultyLevel
    practice_mode: PracticeMode
    status: SessionStatus
    total_questions: int
    primary_questions: int
    followup_questions: int
    answered_questions: int
    skipped_questions: int
    unanswered_questions: int
    active_duration_seconds: int
    estimated_duration_minutes: int
    categories_covered: list[str] = Field(default_factory=list)
    completed_at: datetime | None = None
    evaluation_status: Literal["pending_m9_evaluation"] = "pending_m9_evaluation"
    questions_and_answers: list[PublicInterviewQuestionResponse] = Field(default_factory=list)
