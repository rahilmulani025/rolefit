from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.settings import Settings
from app.repositories import candidate_profiles as cp_repo
from app.repositories import interviews as iv_repo
from app.services.speech.audio_validation import ALLOWED_AUDIO_FORMATS, validate_audio_upload
from app.services.speech.base import SpeechTranscriber
from app.services.speech.groq_transcriber import GroqSpeechTranscriber
from app.services.speech.schemas import SpeechCapabilityResponse, TranscriptionResponse

STT_DISCLOSURE = (
    "Audio recordings are sent to the configured speech-to-text provider for transcription, "
    "are not stored by RoleFit after transcription, and can be reviewed and edited "
    "before submission."
)


def get_speech_capabilities(settings: Settings) -> SpeechCapabilityResponse:
    configured = bool(
        settings.stt_enabled
        and settings.stt_provider == "groq"
        and settings.groq_api_key is not None
        and settings.groq_api_key.get_secret_value().strip()
    )
    return SpeechCapabilityResponse(
        enabled=configured,
        provider=settings.stt_provider,
        model=settings.groq_stt_model,
        max_audio_mb=settings.stt_max_audio_mb,
        max_duration_seconds=settings.stt_max_duration_seconds,
        supported_formats=list(ALLOWED_AUDIO_FORMATS),
        disclosure=STT_DISCLOSURE,
    )


def _build_transcriber(settings: Settings) -> SpeechTranscriber:
    if not settings.stt_enabled:
        raise ApiError(503, "stt_disabled", "Speech transcription is currently disabled.")
    if settings.stt_provider == "groq":
        return GroqSpeechTranscriber(settings)
    raise ApiError(503, "stt_provider_unsupported", "Configured STT provider is unsupported.")


def transcribe_question_audio(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    question_id: UUID,
    audio_bytes: bytes,
    consent_external_audio: bool,
    client_duration_seconds: float | None,
    language: str | None,
    settings: Settings,
    transcriber_override: SpeechTranscriber | None = None,
) -> TranscriptionResponse:
    if not consent_external_audio:
        raise ApiError(
            400,
            "external_audio_consent_required",
            "Explicit consent is required before sending audio for transcription.",
        )

    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, _answers_by_q = bundle
    if iv_session.status not in {"ready", "in_progress", "paused"}:
        raise ApiError(
            409,
            "interview_session_not_active",
            "Completed interviews cannot accept new audio transcriptions.",
        )

    if not any(q.id == question_id for q in questions):
        raise ApiError(404, "interview_question_not_found", "Interview question was not found.")

    validated = validate_audio_upload(
        audio_bytes,
        max_audio_mb=settings.stt_max_audio_mb,
        max_duration_seconds=settings.stt_max_duration_seconds,
        client_duration_seconds=client_duration_seconds,
    )

    transcriber = transcriber_override or _build_transcriber(settings)
    try:
        result = transcriber.transcribe(
            validated.data,
            safe_filename=validated.safe_filename,
            content_type=validated.content_type,
            language=language,
            fallback_duration_seconds=validated.duration_seconds,
            warnings=validated.warnings,
        )
    except ApiError as exc:
        cp_repo.record_ai_usage_log(
            session,
            user_id=user_id,
            operation_type="speech_transcription",
            provider=settings.stt_provider,
            model=settings.groq_stt_model,
            prompt_version="stt_v1",
            request_status="failed",
            input_tokens=None,
            output_tokens=None,
            latency_ms=0,
            retry_count=0,
            error_category=exc.code,
        )
        raise

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="speech_transcription",
        provider=result.provider,
        model=result.model,
        prompt_version="stt_v1",
        request_status="succeeded",
        input_tokens=None,
        output_tokens=None,
        latency_ms=result.latency_ms,
        retry_count=0,
        error_category=None,
    )
    return result
