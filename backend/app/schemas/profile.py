from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator


class CareerStage(StrEnum):
    STUDENT = "student"
    FRESH_GRADUATE = "fresh_graduate"
    EARLY_CAREER = "early_career_professional"
    WORKING_PROFESSIONAL = "working_professional"
    OTHER = "other"


FullName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=100, pattern=r"^[^\x00]+$"),
]


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: FullName | None = None
    career_stage: CareerStage | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one field")
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("Full name cannot be null")
        return self


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str | None
    career_stage: CareerStage | None
    created_at: datetime
    updated_at: datetime


class AccountResponse(BaseModel):
    id: UUID
    email: str
