from pydantic import BaseModel, Field


class SpeechCapabilityResponse(BaseModel):
    enabled: bool
    provider: str
    model: str
    max_audio_mb: int
    max_duration_seconds: int
    supported_formats: list[str] = Field(default_factory=list)
    disclosure: str


class TranscriptionResponse(BaseModel):
    transcript: str
    detected_language: str | None = None
    audio_duration_seconds: float | None = None
    provider: str
    model: str
    latency_ms: int
    warnings: list[str] = Field(default_factory=list)
