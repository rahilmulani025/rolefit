from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

INTERVIEW_CONFIG_SCHEMA_VERSION = "1.0"

ContextType = Literal["job_analysis", "resume_profile", "role_only"]
InterviewType = Literal[
    "technical",
    "behavioral",
    "project_based",
    "role_specific",
    "resume_based",
    "mixed",
]
DifficultyLevel = Literal["beginner", "intermediate", "advanced", "adaptive"]
PracticeMode = Literal["self_paced", "simulated"]
QuestionCategory = Literal[
    "technical",
    "behavioral",
    "project_based",
    "role_specific",
    "resume_based",
    "gap_clarification",
]
SessionStatus = Literal[
    "generating",
    "ready",
    "in_progress",
    "paused",
    "completed",
    "abandoned",
    "generation_failed",
]
AnswerStatus = Literal["unanswered", "draft", "submitted", "skipped"]
AnswerInputMode = Literal["typed", "voice_transcribed", "voice_transcribed_edited"]


class VoicePreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_mode: Literal["text", "voice"] = "text"
    read_questions_aloud: bool = False
    speech_language: str = Field(default="en-US", max_length=20)
    speech_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    require_transcript_review: bool = True


class InterviewConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=INTERVIEW_CONFIG_SCHEMA_VERSION, max_length=20)
    context_type: ContextType
    candidate_profile_id: UUID | None = None
    analysis_id: UUID | None = None
    resume_version_id: UUID | None = None
    target_role: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=12000)
    focus_topic: str | None = Field(default=None, max_length=200)
    interview_type: InterviewType = "mixed"
    difficulty: DifficultyLevel = "intermediate"
    primary_question_count: Literal[5, 10, 15, 20] = 10
    practice_mode: PracticeMode = "self_paced"
    adaptive_followups_enabled: bool = True
    max_followups: int = Field(default=3, ge=0, le=3)
    adaptive_difficulty_consent: bool = False
    voice_preferences: VoicePreferences = Field(default_factory=VoicePreferences)
    external_processing_consent: bool

    @model_validator(mode="after")
    def _validate_context_requirements(self) -> "InterviewConfiguration":
        if self.context_type == "job_analysis" and self.analysis_id is None:
            raise ValueError("analysis_id is required when context_type is 'job_analysis'.")
        if self.context_type == "resume_profile" and self.candidate_profile_id is None:
            raise ValueError(
                "candidate_profile_id is required when context_type is 'resume_profile'."
            )
        if self.context_type == "role_only":
            role = (self.target_role or "").strip()
            if len(role) < 2:
                raise ValueError("target_role is required when context_type is 'role_only'.")
            self.target_role = role
        if not self.adaptive_followups_enabled:
            self.max_followups = 0
        return self


class QuestionSourceRef(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_type: Literal[
        "candidate_profile",
        "job_requirement",
        "gap_analysis",
        "role_context",
        "submitted_answer",
    ]
    source_id: str | None = Field(default=None, max_length=64)
    excerpt: str = Field(min_length=1, max_length=320)


class GeneratedQuestionDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sequence_number: int = Field(ge=1, le=20)
    question_text: str = Field(min_length=10, max_length=1200)
    category: QuestionCategory
    difficulty: Literal["beginner", "intermediate", "advanced"]
    topic: str = Field(min_length=2, max_length=120)
    question_intent: str = Field(min_length=5, max_length=400)
    source_type: Literal["candidate_profile", "job_requirement", "gap_analysis", "role_context"]
    candidate_evidence_references: list[QuestionSourceRef] = Field(
        default_factory=list, max_length=6
    )
    job_requirement_references: list[str] = Field(default_factory=list, max_length=8)
    expected_concepts: list[str] = Field(default_factory=list, max_length=10)
    evaluation_criteria: list[str] = Field(default_factory=list, max_length=8)
    followup_eligible: bool = True
    estimated_answer_duration_seconds: int = Field(default=180, ge=60, le=600)


class InterviewQuestionBatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    questions: list[GeneratedQuestionDraft] = Field(min_length=1, max_length=20)
    warnings: list[str] = Field(default_factory=list, max_length=15)


class GeneratedFollowupDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    should_ask: bool = True
    question_text: str = Field(min_length=10, max_length=1000)
    topic: str = Field(min_length=2, max_length=120)
    question_intent: str = Field(min_length=5, max_length=400)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    expected_concepts: list[str] = Field(default_factory=list, max_length=8)
    evaluation_criteria: list[str] = Field(default_factory=list, max_length=6)
    recommended_next_difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    difficulty_adjustment_reason: str | None = Field(default=None, max_length=300)
