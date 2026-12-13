from abc import ABC, abstractmethod

from app.services.speech.schemas import TranscriptionResponse


class SpeechTranscriber(ABC):
    @abstractmethod
    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        safe_filename: str,
        content_type: str,
        language: str | None = None,
        prompt_hint: str | None = None,
        fallback_duration_seconds: float | None = None,
        warnings: list[str] | None = None,
    ) -> TranscriptionResponse:
        raise NotImplementedError
