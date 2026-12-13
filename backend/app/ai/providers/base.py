from abc import ABC, abstractmethod
from dataclasses import dataclass

from pydantic import BaseModel


@dataclass(frozen=True)
class StructuredGenerationRequest:
    system_instructions: str
    user_prompt: str
    response_schema: type[BaseModel]
    schema_name: str
    model: str | None = None
    temperature: float = 0.0
    max_output_tokens: int = 4096
    timeout_seconds: float | None = None


@dataclass(frozen=True)
class AIUsageMetadata:
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int = 0


@dataclass(frozen=True)
class StructuredGenerationResult:
    provider: str
    model: str
    parsed: BaseModel
    usage: AIUsageMetadata


class AIProvider(ABC):
    provider_name: str
    default_model: str

    @abstractmethod
    def generate_structured(
        self, request: StructuredGenerationRequest
    ) -> StructuredGenerationResult:
        """Execute a structured JSON generation request and return validated Pydantic output."""
