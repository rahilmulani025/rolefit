from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

JOB_REQUIREMENTS_SCHEMA_VERSION = "1.0"
MATCHING_VERSION = "rolefit_match_v1"
SCORING_VERSION = "rolefit_score_v1"

RequirementPriority = Literal["required", "preferred", "contextual"]
RequirementCategory = Literal[
    "technical_skill",
    "soft_skill",
    "experience",
    "education",
    "certification",
    "responsibility",
    "domain_knowledge",
    "other",
]
MatchClassification = Literal[
    "matched",
    "partial_match",
    "not_evidenced",
    "underrepresented",
    "not_assessable",
]
MatchingMethod = Literal["exact", "alias", "fuzzy", "semantic_ai", "rule_based"]


class JobEvidenceReference(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_excerpt: str = Field(min_length=1, max_length=320)
    line_hint: int | None = Field(default=None, ge=1)


class ExtractedRequirement(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(default="", max_length=64)
    description: str = Field(min_length=1, max_length=400)
    category: RequirementCategory = "other"
    priority: RequirementPriority = "required"
    alternatives: list[str] = Field(default_factory=list, max_length=10)
    min_years: float | None = Field(default=None, ge=0.0, le=50.0)
    evidence: list[JobEvidenceReference] = Field(default_factory=list, max_length=5)


class JobRequirementsData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: str = Field(default=JOB_REQUIREMENTS_SCHEMA_VERSION, max_length=20)
    job_title: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    seniority: str | None = Field(default=None, max_length=80)
    employment_type: str | None = Field(default=None, max_length=80)
    required_technical_skills: list[ExtractedRequirement] = Field(
        default_factory=list, max_length=50
    )
    preferred_technical_skills: list[ExtractedRequirement] = Field(
        default_factory=list, max_length=40
    )
    required_soft_skills: list[ExtractedRequirement] = Field(default_factory=list, max_length=25)
    preferred_soft_skills: list[ExtractedRequirement] = Field(default_factory=list, max_length=25)
    minimum_experience_years: float | None = Field(default=None, ge=0.0, le=50.0)
    experience_requirements: list[ExtractedRequirement] = Field(default_factory=list, max_length=20)
    education_requirements: list[ExtractedRequirement] = Field(default_factory=list, max_length=15)
    certifications: list[ExtractedRequirement] = Field(default_factory=list, max_length=20)
    responsibilities: list[ExtractedRequirement] = Field(default_factory=list, max_length=30)
    domain_knowledge: list[ExtractedRequirement] = Field(default_factory=list, max_length=20)
    relevant_keywords: list[str] = Field(default_factory=list, max_length=60)
    other_requirements: list[ExtractedRequirement] = Field(default_factory=list, max_length=20)
    warnings: list[str] = Field(default_factory=list, max_length=40)


class CandidateMatchEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_type: Literal[
        "skill",
        "work_experience",
        "internship",
        "project",
        "education",
        "certification",
        "resume_text",
    ]
    label: str = Field(min_length=1, max_length=200)
    excerpt: str | None = Field(default=None, max_length=320)


class RequirementMatchResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    requirement_id: str
    description: str
    category: RequirementCategory
    priority: RequirementPriority
    classification: MatchClassification
    matching_method: MatchingMethod
    explanation: str
    candidate_evidence: list[CandidateMatchEvidence] = Field(default_factory=list)
    job_evidence: list[JobEvidenceReference] = Field(default_factory=list)
    review_warning: str | None = None


class SemanticMatchDecision(BaseModel):
    model_config = ConfigDict(extra="ignore")

    requirement_id: str = Field(min_length=1, max_length=64)
    classification: Literal["matched", "partial_match", "not_evidenced", "underrepresented"]
    explanation: str = Field(min_length=1, max_length=400)
    evidence_excerpts: list[str] = Field(default_factory=list, max_length=5)


class SemanticMatchBatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    decisions: list[SemanticMatchDecision] = Field(default_factory=list, max_length=30)
