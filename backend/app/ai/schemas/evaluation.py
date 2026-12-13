from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EVALUATION_SCHEMA_VERSION = "1.0"
RUBRIC_VERSION = "1.0"
SCORING_METHODOLOGY_VERSION = "interview_score_v1"

EvaluationRunStatus = Literal[
    "not_requested",
    "queued",
    "evaluating",
    "partially_completed",
    "completed",
    "failed",
]

ConceptStatus = Literal["demonstrated", "missing", "incorrect", "alternative_valid"]


class CriterionAssessmentDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    criterion_id: str = Field(min_length=1, max_length=64)
    rating: int = Field(ge=0, le=100)
    applicable: bool = True
    explanation: str = Field(min_length=3, max_length=600)
    evidence_references: list[str] = Field(default_factory=list, max_length=6)


class ConceptAssessmentDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    concept: str = Field(min_length=1, max_length=160)
    status: ConceptStatus
    explanation: str = Field(min_length=3, max_length=400)
    evidence_excerpt: str | None = Field(default=None, max_length=320)


class AnswerEvaluationDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question_id: str = Field(min_length=1, max_length=64)
    criterion_assessments: list[CriterionAssessmentDraft] = Field(min_length=1, max_length=10)
    concept_assessments: list[ConceptAssessmentDraft] = Field(default_factory=list, max_length=12)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    improvement_areas: list[str] = Field(default_factory=list, max_length=6)
    concise_feedback: str = Field(min_length=5, max_length=1200)
    suggested_answer: str = Field(min_length=5, max_length=2500)
    study_topics: list[str] = Field(default_factory=list, max_length=8)
    assessment_limitations: list[str] = Field(default_factory=list, max_length=5)


class AnswerEvaluationBatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    evaluations: list[AnswerEvaluationDraft] = Field(min_length=1, max_length=10)
