from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas.candidate_profile import EvidenceReference

RESUME_DOCUMENT_SCHEMA_VERSION = "1.0"

DocumentProvenance = Literal[
    "original_resume",
    "ai_extracted",
    "user_added",
    "user_corrected",
    "optimization_accepted",
    "optimization_edited",
]

RecommendationCategory = Literal[
    "professional_summary",
    "skills_organization",
    "experience_rewrite",
    "internship_rewrite",
    "project_rewrite",
    "keyword_alignment",
    "section_reordering",
    "clarity_improvement",
    "grammar_improvement",
    "achievement_emphasis",
    "education_presentation",
    "certification_presentation",
    "clarification_required",
    "skill_development",
]

OperationType = Literal[
    "replace_text",
    "add_supported_entry",
    "remove_redundant_content",
    "reorder_section",
    "reorder_entries",
    "reorganize_skills",
    "request_clarification",
    "advisory_only",
]

RecommendationPriority = Literal["high", "medium", "low"]
ValidationStatus = Literal["valid", "needs_clarification", "rejected_unsupported"]
ReviewStatus = Literal["pending", "accepted", "rejected", "edited"]

DEFAULT_SECTION_ORDER: list[str] = [
    "professional_summary",
    "technical_skills",
    "work_experience",
    "internships",
    "projects",
    "education",
    "certifications",
    "achievements",
    "publications",
    "languages",
    "soft_skills",
    "additional_sections",
]


class ContactInformationBlock(BaseModel):
    model_config = ConfigDict(extra="ignore")

    full_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=60)
    location: str | None = Field(default=None, max_length=200)
    links: list[str] = Field(default_factory=list, max_length=15)
    raw_lines: list[str] = Field(default_factory=list, max_length=20)


class DocumentSkillItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=80)
    origin: DocumentProvenance = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class DocumentTextItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=500)
    origin: DocumentProvenance = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class DocumentEducationEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    institution: str = Field(min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=150)
    specialization: str | None = Field(default=None, max_length=150)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    grade: str | None = Field(default=None, max_length=40)
    origin: DocumentProvenance = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class DocumentExperienceEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    organization: str = Field(min_length=1, max_length=200)
    job_title: str = Field(min_length=1, max_length=150)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=1500)
    responsibilities: list[str] = Field(default_factory=list, max_length=25)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    achievements: list[str] = Field(default_factory=list, max_length=15)
    origin: DocumentProvenance = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class DocumentProjectEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1500)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    responsibilities: list[str] = Field(default_factory=list, max_length=25)
    outcomes: list[str] = Field(default_factory=list, max_length=15)
    links: list[str] = Field(default_factory=list, max_length=10)
    origin: DocumentProvenance = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class DocumentCertificationEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=150)
    issue_date: str | None = Field(default=None, max_length=40)
    expiry_date: str | None = Field(default=None, max_length=40)
    origin: DocumentProvenance = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class DocumentAdditionalSection(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    heading: str = Field(min_length=1, max_length=150)
    section_type: str = Field(default="additional_information", max_length=64)
    content_items: list[str] = Field(default_factory=list, max_length=40)
    origin: DocumentProvenance = "original_resume"


class ResumeDocumentData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: str = Field(default=RESUME_DOCUMENT_SCHEMA_VERSION, max_length=20)
    contact_information: ContactInformationBlock = Field(default_factory=ContactInformationBlock)
    professional_summary: str | None = Field(default=None, max_length=2500)
    technical_skills: list[DocumentSkillItem] = Field(default_factory=list, max_length=120)
    soft_skills: list[DocumentTextItem] = Field(default_factory=list, max_length=60)
    education: list[DocumentEducationEntry] = Field(default_factory=list, max_length=25)
    work_experience: list[DocumentExperienceEntry] = Field(default_factory=list, max_length=30)
    internships: list[DocumentExperienceEntry] = Field(default_factory=list, max_length=20)
    projects: list[DocumentProjectEntry] = Field(default_factory=list, max_length=30)
    certifications: list[DocumentCertificationEntry] = Field(default_factory=list, max_length=35)
    achievements: list[DocumentTextItem] = Field(default_factory=list, max_length=40)
    publications: list[DocumentTextItem] = Field(default_factory=list, max_length=40)
    languages: list[DocumentTextItem] = Field(default_factory=list, max_length=25)
    additional_sections: list[DocumentAdditionalSection] = Field(
        default_factory=list, max_length=20
    )
    section_order: list[str] = Field(
        default_factory=lambda: list(DEFAULT_SECTION_ORDER), max_length=20
    )


class OptimizationEvidenceRef(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_section_id: str | None = Field(default=None, max_length=64)
    source_entry_id: str | None = Field(default=None, max_length=64)
    source_excerpt: str = Field(min_length=1, max_length=320)


class OptimizationRecommendationDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: RecommendationCategory
    priority: RecommendationPriority = "medium"
    target_section_id: str = Field(min_length=1, max_length=64)
    target_entry_id: str | None = Field(default=None, max_length=64)
    operation_type: OperationType
    original_content: str | None = Field(default=None, max_length=2500)
    suggested_content: str = Field(min_length=1, max_length=2500)
    rationale: str = Field(min_length=1, max_length=1000)
    candidate_evidence_references: list[OptimizationEvidenceRef] = Field(
        default_factory=list, max_length=10
    )
    job_requirement_references: list[str] = Field(default_factory=list, max_length=15)
    factual_claims: list[str] = Field(default_factory=list, max_length=15)
    uncertainty_note: str | None = Field(default=None, max_length=400)


class OptimizationGenerationBatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    recommendations: list[OptimizationRecommendationDraft] = Field(
        default_factory=list, max_length=25
    )
    warnings: list[str] = Field(default_factory=list, max_length=20)
