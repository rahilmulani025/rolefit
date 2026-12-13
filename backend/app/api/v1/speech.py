from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.core.errors import ApiError
from app.core.settings import Settings, get_settings
from app.services.speech import transcription_service
from app.services.speech.schemas import SpeechCapabilityResponse, TranscriptionResponse

router = APIRouter(tags=["speech"])


@router.get("/speech/capabilities", response_model=SpeechCapabilityResponse)
def get_speech_capabilities_endpoint(
    current_user: CurrentUser,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SpeechCapabilityResponse:
    _ = current_user
    response.headers["Cache-Control"] = "private, no-store"
    return transcription_service.get_speech_capabilities(settings)


@router.post(
    "/interview-sessions/{session_id}/questions/{question_id}/transcribe",
    response_model=TranscriptionResponse,
)
async def transcribe_interview_answer_endpoint(
    session_id: UUID,
    question_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    audio: Annotated[UploadFile, File(...)],
    consent_external_audio: Annotated[bool, Form(...)],
    duration_seconds: Annotated[float | None, Form()] = None,
    language: Annotated[str | None, Form()] = None,
) -> TranscriptionResponse:
    response.headers["Cache-Control"] = "private, no-store"
    max_bytes = settings.stt_max_audio_mb * 1024 * 1024
    raw = await audio.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ApiError(
            413,
            "audio_file_too_large",
            f"Audio recording exceeds the {settings.stt_max_audio_mb} MB upload limit.",
        )
    return transcription_service.transcribe_question_audio(
        session,
        user_id=current_user.id,
        session_id=session_id,
        question_id=question_id,
        audio_bytes=raw,
        consent_external_audio=consent_external_audio,
        client_duration_seconds=duration_seconds,
        language=language,
        settings=settings,
    )
