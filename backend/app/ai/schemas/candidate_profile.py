from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CANDIDATE_PROFILE_SCHEMA_VERSION = "1.0"

EntryOrigin = Literal["ai_extracted", "user_added", "user_corrected"]


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_section_id: str | None = Field(default=None, max_length=64)
    source_page: int | None = Field(default=None, ge=1)
    source_paragraph: int | None = Field(default=None, ge=0)
    source_excerpt: str = Field(min_length=1, max_length=320)


class TechnicalSkill(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=80)
    origin: EntryOrigin = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class EducationEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    institution: str = Field(min_length=1, max_length=200)
    degree: str | None = Field(default=None, max_length=150)
    specialization: str | None = Field(default=None, max_length=150)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    grade: str | None = Field(default=None, max_length=40)
    origin: EntryOrigin = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class ExperienceEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    organization: str = Field(min_length=1, max_length=200)
    job_title: str = Field(min_length=1, max_length=150)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=1000)
    responsibilities: list[str] = Field(default_factory=list, max_length=20)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    achievements: list[str] = Field(default_factory=list, max_length=15)
    origin: EntryOrigin = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class ProjectEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    responsibilities: list[str] = Field(default_factory=list, max_length=20)
    outcomes: list[str] = Field(default_factory=list, max_length=15)
    links: list[str] = Field(default_factory=list, max_length=10)
    origin: EntryOrigin = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class CertificationEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=150)
    issue_date: str | None = Field(default=None, max_length=40)
    expiry_date: str | None = Field(default=None, max_length=40)
    origin: EntryOrigin = "ai_extracted"
    evidence_references: list[EvidenceReference] = Field(default_factory=list, max_length=10)


class CandidateProfileWarning(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=400)
    section: str | None = Field(default=None, max_length=80)


class CandidateProfileData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: str = Field(default=CANDIDATE_PROFILE_SCHEMA_VERSION, max_length=20)
    professional_summary: str | None = Field(default=None, max_length=2000)
    technical_skills: list[TechnicalSkill] = Field(default_factory=list, max_length=100)
    soft_skills: list[str] = Field(default_factory=list, max_length=50)
    education: list[EducationEntry] = Field(default_factory=list, max_length=20)
    work_experience: list[ExperienceEntry] = Field(default_factory=list, max_length=25)
    internships: list[ExperienceEntry] = Field(default_factory=list, max_length=15)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=25)
    certifications: list[CertificationEntry] = Field(default_factory=list, max_length=30)
    achievements: list[str] = Field(default_factory=list, max_length=30)
    publications: list[str] = Field(default_factory=list, max_length=30)
    languages: list[str] = Field(default_factory=list, max_length=20)
    additional_information: list[str] = Field(default_factory=list, max_length=30)
    warnings: list[CandidateProfileWarning] = Field(default_factory=list, max_length=50)
