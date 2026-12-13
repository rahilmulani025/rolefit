import io
import time

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)

from app.core.errors import ApiError
from app.core.settings import Settings
from app.services.speech.base import SpeechTranscriber
from app.services.speech.schemas import TranscriptionResponse

TECHNICAL_VOCAB_HINT = (
    "Python, FastAPI, PostgreSQL, SQLAlchemy, JavaScript, TypeScript, "
    "C++, C#, .NET, Docker, REST API, async/await, Redis, Kubernetes."
)


class GroqSpeechTranscriber(SpeechTranscriber):
    def __init__(self, settings: Settings) -> None:
        if settings.groq_api_key is None or not settings.groq_api_key.get_secret_value().strip():
            raise ApiError(
                503,
                "stt_provider_unconfigured",
                "Speech transcription provider is not configured.",
            )
        self._client = Groq(
            api_key=settings.groq_api_key.get_secret_value(),
            timeout=float(settings.stt_timeout_seconds),
            max_retries=1,
        )
        self._model = settings.groq_stt_model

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
        start = time.monotonic()
        buf = io.BytesIO(audio_bytes)
        buf.name = safe_filename
        try:
            kwargs: dict = {
                "file": (safe_filename, buf, content_type),
                "model": self._model,
                "response_format": "verbose_json",
                "prompt": prompt_hint or TECHNICAL_VOCAB_HINT,
            }
            if language and language.strip():
                kwargs["language"] = language.strip()[:12]
            result = self._client.audio.transcriptions.create(**kwargs)
        except RateLimitError:
            raise ApiError(
                429,
                "stt_rate_limited",
                "Speech transcription provider rate limit reached. "
                "Please try again shortly or type your answer.",
            ) from None
        except AuthenticationError:
            raise ApiError(
                503,
                "stt_provider_auth_failed",
                "Speech transcription provider authentication failed.",
            ) from None
        except APITimeoutError:
            raise ApiError(
                504,
                "stt_timeout",
                "Speech transcription timed out. "
                "Please try a shorter recording or type your answer.",
            ) from None
        except APIConnectionError:
            raise ApiError(
                503,
                "stt_provider_unavailable",
                "Speech transcription provider is temporarily unreachable.",
            ) from None
        except APIStatusError as exc:
            if exc.status_code == 400:
                raise ApiError(
                    400,
                    "stt_rejected_audio",
                    "Audio recording could not be transcribed. "
                    "Please record again or type your answer.",
                ) from None
            raise ApiError(
                503,
                "stt_provider_error",
                "Speech transcription failed due to a provider error.",
            ) from None

        latency_ms = max(1, int((time.monotonic() - start) * 1000))
        text = str(getattr(result, "text", "") or "").strip()
        detected_language = getattr(result, "language", None)
        raw_duration = getattr(result, "duration", None)
        duration = (
            round(float(raw_duration), 2)
            if isinstance(raw_duration, (int, float)) and raw_duration > 0
            else fallback_duration_seconds
        )
        out_warnings = list(warnings or [])
        if not text:
            out_warnings.append("No speech was detected in the recording.")

        return TranscriptionResponse(
            transcript=text,
            detected_language=str(detected_language) if detected_language else None,
            audio_duration_seconds=duration,
            provider="groq",
            model=self._model,
            latency_ms=latency_ms,
            warnings=out_warnings,
        )
