from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.ai.schemas.candidate_profile import CandidateProfileData

ReviewStatus = Literal["needs_review", "corrected", "confirmed"]
GenerationStatus = Literal["completed", "completed_with_warnings", "failed"]


class CandidateProfileGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool = False
    allow_fallback: bool = False


class CandidateProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_data: CandidateProfileData


class CandidateProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    resume_id: UUID
    schema_version: str
    profile_data: CandidateProfileData
    original_ai_profile_data: CandidateProfileData
    pending_ai_profile_data: CandidateProfileData | None = None
    review_status: ReviewStatus
    generation_status: GenerationStatus
    provider: str
    model: str
    prompt_version: str
    source_checksum: str
    created_at: datetime
    updated_at: datetime
    confirmed_at: datetime | None = None


class AICapabilityStatusResponse(BaseModel):
    available: bool
    primary_provider: str | None = None
    fallback_available: bool = False
    fallback_provider: str | None = None
