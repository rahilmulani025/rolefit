import threading
import time
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.ai.exceptions import AIProviderError
from app.ai.grounding import validate_and_ground_profile
from app.ai.privacy import prepare_resume_for_ai
from app.ai.prompts.candidate_profile_extraction_v1 import (
    PROMPT_VERSION,
    SYSTEM_INSTRUCTIONS,
    build_user_prompt,
)
from app.ai.providers.base import StructuredGenerationRequest
from app.ai.providers.factory import is_provider_configured
from app.ai.providers.gemini_provider import DEFAULT_GEMINI_MODEL
from app.ai.providers.groq_provider import DEFAULT_GROQ_MODEL
from app.ai.schemas.candidate_profile import (
    CANDIDATE_PROFILE_SCHEMA_VERSION,
    CandidateProfileData,
)
from app.ai.service import AIService
from app.core.auth import AuthenticatedUser
from app.core.errors import ApiError
from app.core.settings import Settings
from app.models.candidate_profile import CandidateProfile
from app.repositories import candidate_profiles as cp_repo
from app.repositories import resumes as resume_repo

OPERATION_TYPE = "candidate_profile_extraction"

_LOCK = threading.Lock()
_IN_FLIGHT_KEYS: set[tuple[UUID, UUID]] = set()


@contextmanager
def _session_for_user(session_factory: sessionmaker, user_id: UUID):
    with session_factory.begin() as session:
        session.execute(
            text("SELECT set_config('request.jwt.claim.sub', :subject, true)"),
            {"subject": str(user_id)},
        )
        yield session


def _configured_model_for_provider(settings: Settings) -> str:
    if settings.ai_provider == "groq":
        return (settings.groq_model or "").strip() or DEFAULT_GROQ_MODEL
    if settings.ai_provider == "gemini":
        return (settings.gemini_model or "").strip() or DEFAULT_GEMINI_MODEL
    return "unconfigured"


def _acquire_generation_slot(user_id: UUID, resume_id: UUID) -> None:
    key = (user_id, resume_id)
    with _LOCK:
        if key in _IN_FLIGHT_KEYS:
            raise ApiError(
                409,
                "generation_in_progress",
                "Candidate profile generation is already in progress for this resume.",
            )
        _IN_FLIGHT_KEYS.add(key)


def _release_generation_slot(user_id: UUID, resume_id: UUID) -> None:
    with _LOCK:
        _IN_FLIGHT_KEYS.discard((user_id, resume_id))


def get_ai_capabilities(settings: Settings) -> dict:
    primary_ok = is_provider_configured(settings.ai_provider, settings)
    fallback_ok = (
        settings.ai_fallback_enabled
        and settings.ai_fallback_provider is not None
        and settings.ai_fallback_provider != settings.ai_provider
        and is_provider_configured(settings.ai_fallback_provider, settings)
    )
    return {
        "available": primary_ok,
        "primary_provider": settings.ai_provider if primary_ok else None,
        "fallback_available": fallback_ok,
        "fallback_provider": settings.ai_fallback_provider if fallback_ok else None,
    }


def generate_candidate_profile_for_resume(
    *,
    settings: Settings,
    session_factory: sessionmaker,
    user: AuthenticatedUser,
    resume_id: UUID,
    consent_external_ai: bool,
    allow_fallback: bool = False,
    force_regenerate: bool = False,
) -> CandidateProfile:
    if not consent_external_ai:
        raise ApiError(
            422,
            "ai_consent_required",
            "Explicit confirmation is required before sending resume content to the AI provider.",
        )

    _acquire_generation_slot(user.id, resume_id)
    try:
        # Step 1: Read resume, extraction, and any cached profile in a short DB transaction.
        with _session_for_user(session_factory, user.id) as session:
            result = resume_repo.get_extraction_for_user(session, user.id, resume_id)
            if result is None:
                raise ApiError(404, "resume_not_found", "Resume not found.")
            resume, extraction = result

            if resume.processing_status not in {"completed", "completed_with_warnings"}:
                raise ApiError(
                    422,
                    "unusable_resume_extraction",
                    "Resume must finish processing before generating a candidate profile.",
                )

            is_image_only = bool(extraction.extraction_metadata.get("is_image_only", False))
            if is_image_only or not extraction.normalized_text.strip():
                raise ApiError(
                    422,
                    "unusable_resume_extraction",
                    "No usable text was extracted from this resume. "
                    "Upload a text-based PDF or DOCX.",
                )

            existing = cp_repo.get_candidate_profile_by_resume(session, user.id, resume_id)
            expected_model = _configured_model_for_provider(settings)
            if (
                not force_regenerate
                and existing is not None
                and existing.source_checksum == resume.checksum
                and existing.schema_version == CANDIDATE_PROFILE_SCHEMA_VERSION
                and existing.prompt_version == PROMPT_VERSION
                and existing.provider == settings.ai_provider
                and existing.model == expected_model
                and existing.generation_status != "failed"
            ):
                session.expunge(existing)
                return existing

            normalized_text = extraction.normalized_text
            detected_sections = list(extraction.detected_sections)
            source_checksum = resume.checksum

        # Step 2: Prepare privacy-filtered input outside DB transaction.
        try:
            prepared = prepare_resume_for_ai(
                normalized_text=normalized_text,
                detected_sections=detected_sections,
                max_input_chars=settings.ai_max_input_chars,
            )
        except AIProviderError as exc:
            raise exc.to_api_error() from None

        request = StructuredGenerationRequest(
            system_instructions=SYSTEM_INSTRUCTIONS,
            user_prompt=build_user_prompt(prepared.prompt_text),
            response_schema=CandidateProfileData,
            schema_name="CandidateProfileData",
            temperature=0.0,
            max_output_tokens=settings.ai_max_output_tokens,
            timeout_seconds=float(settings.ai_timeout_seconds),
        )

        # Step 3: Call external AI provider (no DB transaction held open).
        started = time.monotonic()
        try:
            outcome = AIService(settings).generate_structured(
                request, allow_fallback=allow_fallback
            )
        except AIProviderError as exc:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            with _session_for_user(session_factory, user.id) as log_session:
                cp_repo.record_ai_usage_log(
                    log_session,
                    user_id=user.id,
                    operation_type=OPERATION_TYPE,
                    provider=settings.ai_provider or "unconfigured",
                    model=_configured_model_for_provider(settings),
                    prompt_version=PROMPT_VERSION,
                    request_status="failed",
                    input_tokens=None,
                    output_tokens=None,
                    latency_ms=elapsed_ms,
                    retry_count=0,
                    error_category=exc.error_category,
                )
            raise exc.to_api_error() from None

        # Step 4: Validate evidence grounding against source resume text.
        parsed_profile = CandidateProfileData.model_validate(outcome.result.parsed)
        grounded = validate_and_ground_profile(
            parsed_profile,
            grounding_corpus=prepared.grounding_corpus,
            valid_section_ids=prepared.valid_section_ids,
        )
        gen_status = "completed_with_warnings" if grounded.warnings else "completed"

        # Step 5: Persist candidate profile and AI usage metadata.
        with _session_for_user(session_factory, user.id) as save_session:
            saved = cp_repo.upsert_generated_candidate_profile(
                save_session,
                user_id=user.id,
                resume_id=resume_id,
                profile_data=grounded,
                generation_status=gen_status,
                provider=outcome.result.provider,
                model=outcome.result.model,
                prompt_version=PROMPT_VERSION,
                source_checksum=source_checksum,
            )
            cp_repo.record_ai_usage_log(
                save_session,
                user_id=user.id,
                operation_type=OPERATION_TYPE,
                provider=outcome.result.provider,
                model=outcome.result.model,
                prompt_version=PROMPT_VERSION,
                request_status="succeeded",
                input_tokens=outcome.result.usage.input_tokens,
                output_tokens=outcome.result.usage.output_tokens,
                latency_ms=outcome.result.usage.latency_ms,
                retry_count=outcome.retry_count,
                error_category=None,
            )
            save_session.expunge(saved)
            return saved
    finally:
        _release_generation_slot(user.id, resume_id)


def regenerate_candidate_profile_by_id(
    *,
    settings: Settings,
    session_factory: sessionmaker,
    user: AuthenticatedUser,
    profile_id: UUID,
    consent_external_ai: bool,
    allow_fallback: bool = False,
) -> CandidateProfile:
    with _session_for_user(session_factory, user.id) as session:
        existing = cp_repo.get_candidate_profile_by_id(session, user.id, profile_id)
        if existing is None:
            raise ApiError(404, "candidate_profile_not_found", "Candidate profile not found.")
        resume_id = existing.resume_id

    return generate_candidate_profile_for_resume(
        settings=settings,
        session_factory=session_factory,
        user=user,
        resume_id=resume_id,
        consent_external_ai=consent_external_ai,
        allow_fallback=allow_fallback,
        force_regenerate=True,
    )
