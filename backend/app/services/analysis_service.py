import hashlib
import json
import threading
import time
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.ai.exceptions import AIProviderError
from app.ai.jd_grounding import validate_and_ground_job_requirements
from app.ai.prompts.job_description_extraction_v1 import PROMPT_VERSION as JD_PROMPT_VERSION
from app.ai.prompts.job_description_extraction_v1 import (
    SYSTEM_INSTRUCTIONS as JD_SYSTEM_INSTRUCTIONS,
)
from app.ai.prompts.job_description_extraction_v1 import build_user_prompt as build_jd_user_prompt
from app.ai.providers.base import StructuredGenerationRequest
from app.ai.schemas.candidate_profile import CandidateProfileData
from app.ai.schemas.job_analysis import (
    JOB_REQUIREMENTS_SCHEMA_VERSION,
    MATCHING_VERSION,
    SCORING_VERSION,
    JobRequirementsData,
)
from app.ai.service import AIService
from app.core.auth import AuthenticatedUser
from app.core.errors import ApiError
from app.core.settings import Settings
from app.repositories import analyses as analysis_repo
from app.repositories import candidate_profiles as cp_repo
from app.repositories import resumes as resume_repo
from app.schemas.job_analysis import AnalysisResponse, TargetJobSummary
from app.services.matching_engine import MATCHING_PROMPT_VERSION, run_hybrid_matching
from app.services.scoring_engine import compute_rolefit_score

_LOCK = threading.Lock()
_IN_FLIGHT: set[tuple[UUID, UUID, str]] = set()


@contextmanager
def _session_for_user(session_factory: sessionmaker, user_id: UUID):
    with session_factory.begin() as session:
        session.execute(
            text("SELECT set_config('request.jwt.claim.sub', :subject, true)"),
            {"subject": str(user_id)},
        )
        yield session


def _sha256(text_val: str) -> str:
    return hashlib.sha256(text_val.encode("utf-8")).hexdigest()


def _compute_fingerprint(
    *,
    resume_checksum: str,
    profile_data: dict,
    desc_checksum: str,
    role_title: str,
) -> str:
    payload = json.dumps(
        {
            "resume_checksum": resume_checksum,
            "profile_data": profile_data,
            "desc_checksum": desc_checksum,
            "role_title": role_title,
            "matching_version": MATCHING_VERSION,
            "scoring_version": SCORING_VERSION,
        },
        sort_keys=True,
    )
    return _sha256(payload)


def _acquire_slot(user_id: UUID, resume_id: UUID, desc_checksum: str) -> None:
    key = (user_id, resume_id, desc_checksum)
    with _LOCK:
        if key in _IN_FLIGHT:
            raise ApiError(
                409,
                "analysis_in_progress",
                "Job analysis is already running for this resume and job description.",
            )
        _IN_FLIGHT.add(key)


def _release_slot(user_id: UUID, resume_id: UUID, desc_checksum: str) -> None:
    with _LOCK:
        _IN_FLIGHT.discard((user_id, resume_id, desc_checksum))


def _to_response(
    analysis,
    target_job,
    job_req,
    resume,
) -> AnalysisResponse:
    return AnalysisResponse(
        id=analysis.id,
        resume_id=analysis.resume_id,
        resume_display_name=resume.display_name,
        candidate_profile_id=analysis.candidate_profile_id,
        target_job=TargetJobSummary.model_validate(target_job),
        analysis_status=analysis.analysis_status,
        matching_version=analysis.matching_version,
        scoring_version=analysis.scoring_version,
        overall_score=analysis.overall_score,
        interpretation=analysis.interpretation,
        component_scores=analysis.component_scores,
        default_weights=analysis.default_weights,
        effective_weights=analysis.effective_weights,
        assessment_coverage=analysis.assessment_coverage,
        requirements=JobRequirementsData.model_validate(job_req.requirements_data),
        match_results=analysis.match_results,
        gap_analysis=analysis.gap_analysis,
        improvement_opportunities=analysis.improvement_opportunities,
        warnings=analysis.warnings,
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
    )


def run_job_analysis(
    *,
    settings: Settings,
    session_factory: sessionmaker,
    user: AuthenticatedUser,
    resume_id: UUID,
    role_title: str,
    company_name: str | None,
    location: str | None,
    job_description: str,
    consent_external_ai: bool,
    allow_fallback: bool = False,
    force_reanalyze: bool = False,
) -> AnalysisResponse:
    if not consent_external_ai:
        raise ApiError(
            422,
            "ai_consent_required",
            "Explicit confirmation is required before sending job and profile data for AI.",
        )

    desc_checksum = _sha256(job_description)
    _acquire_slot(user.id, resume_id, desc_checksum)

    try:
        # Transaction 1: Verify resume, extraction, confirmed candidate profile, and cache.
        with _session_for_user(session_factory, user.id) as session:
            ext_res = resume_repo.get_extraction_for_user(session, user.id, resume_id)
            if ext_res is None:
                raise ApiError(404, "resume_not_found", "Resume not found.")
            resume, extraction = ext_res

            if resume.processing_status not in {"completed", "completed_with_warnings"}:
                raise ApiError(
                    422,
                    "unusable_resume_extraction",
                    "Resume must finish processing before running job analysis.",
                )
            if (
                extraction.extraction_metadata.get("is_image_only")
                or not extraction.normalized_text.strip()
            ):
                raise ApiError(
                    422,
                    "unusable_resume_extraction",
                    "No usable text was extracted from this resume.",
                )

            cp = cp_repo.get_candidate_profile_by_resume(session, user.id, resume_id)
            if cp is None:
                raise ApiError(
                    422,
                    "candidate_profile_required",
                    "Generate and confirm a candidate profile before running job analysis.",
                )
            if cp.review_status != "confirmed":
                raise ApiError(
                    422,
                    "candidate_profile_not_confirmed",
                    "Confirm your candidate profile before running job analysis.",
                )

            fingerprint = _compute_fingerprint(
                resume_checksum=resume.checksum,
                profile_data=cp.profile_data,
                desc_checksum=desc_checksum,
                role_title=role_title,
            )
            if not force_reanalyze:
                cached = analysis_repo.get_cached_analysis(
                    session, user_id=user.id, source_fingerprint=fingerprint
                )
                if cached is not None:
                    bundle = analysis_repo.get_analysis_bundle(session, user.id, cached.id)
                    if bundle is not None:
                        return _to_response(*bundle)

            target_job = analysis_repo.get_or_create_target_job(
                session,
                user_id=user.id,
                role_title=role_title,
                company_name=company_name,
                location=location,
                job_description=job_description,
                description_checksum=desc_checksum,
            )
            cached_req = analysis_repo.get_cached_job_requirements(
                session,
                user_id=user.id,
                target_job_id=target_job.id,
                source_checksum=desc_checksum,
                prompt_version=JD_PROMPT_VERSION,
                schema_version=JOB_REQUIREMENTS_SCHEMA_VERSION,
            )

            target_job_id = target_job.id
            cached_req_id = cached_req.id if cached_req is not None else None
            cached_req_data = (
                JobRequirementsData.model_validate(cached_req.requirements_data)
                if cached_req is not None
                else None
            )
            profile_id = cp.id
            profile_snapshot = dict(cp.profile_data)
            profile_model = CandidateProfileData.model_validate(cp.profile_data)
            normalized_resume_text = extraction.normalized_text
            detected_sections = list(extraction.detected_sections)
            extraction_metadata = dict(extraction.extraction_metadata)
            extraction_warnings = list(extraction.warnings)

        # Step 2: Extract JD requirements outside DB transaction if not cached.
        jd_usage = None
        jd_retries = 0
        jd_provider = settings.ai_provider or "groq"
        jd_model = settings.groq_model or "openai/gpt-oss-120b"
        if cached_req_data is None:
            jd_req = StructuredGenerationRequest(
                system_instructions=JD_SYSTEM_INSTRUCTIONS,
                user_prompt=build_jd_user_prompt(role_title, company_name, job_description),
                response_schema=JobRequirementsData,
                schema_name="JobRequirementsData",
                temperature=0.0,
                max_output_tokens=settings.ai_max_output_tokens,
                timeout_seconds=float(settings.ai_timeout_seconds),
            )
            started = time.monotonic()
            try:
                outcome = AIService(settings).generate_structured(
                    jd_req, allow_fallback=allow_fallback
                )
            except AIProviderError as exc:
                elapsed = int((time.monotonic() - started) * 1000)
                with _session_for_user(session_factory, user.id) as log_s:
                    cp_repo.record_ai_usage_log(
                        log_s,
                        user_id=user.id,
                        operation_type="job_description_extraction",
                        provider=jd_provider,
                        model=jd_model,
                        prompt_version=JD_PROMPT_VERSION,
                        request_status="failed",
                        input_tokens=None,
                        output_tokens=None,
                        latency_ms=elapsed,
                        retry_count=0,
                        error_category=exc.error_category,
                    )
                raise exc.to_api_error() from None

            jd_usage = outcome.result.usage
            jd_retries = outcome.retry_count
            jd_provider = outcome.result.provider
            jd_model = outcome.result.model
            grounded_reqs = validate_and_ground_job_requirements(
                JobRequirementsData.model_validate(outcome.result.parsed),
                job_description,
            )
        else:
            grounded_reqs = cached_req_data

        # Step 3: Hybrid matching (deterministic + bounded AI semantic + validation).
        match_results, match_usage, match_retries = run_hybrid_matching(
            profile=profile_model,
            normalized_resume_text=normalized_resume_text,
            requirements=grounded_reqs,
            settings=settings,
            use_ai_semantic=True,
        )

        # Step 4: Deterministic Python scoring engine.
        score_bundle = compute_rolefit_score(
            profile=profile_model,
            requirements=grounded_reqs,
            matches=match_results,
            normalized_resume_text=normalized_resume_text,
            detected_sections=detected_sections,
            extraction_metadata=extraction_metadata,
            extraction_warnings=extraction_warnings,
        )

        all_warnings = list(grounded_reqs.warnings)
        for m in match_results:
            if m.review_warning:
                all_warnings.append(m.review_warning)
        if score_bundle["assessment_coverage"]["not_assessable_components"]:
            all_warnings.append(
                "Some scoring components could not be assessed and were excluded "
                "from effective weights."
            )
        analysis_status = "completed_with_warnings" if all_warnings else "completed"

        # Step 5: Persist requirements (if new), analysis snapshot, and usage logs.
        with _session_for_user(session_factory, user.id) as save_s:
            if cached_req_id is None:
                req_rec = analysis_repo.create_job_requirements(
                    save_s,
                    user_id=user.id,
                    target_job_id=target_job_id,
                    schema_version=JOB_REQUIREMENTS_SCHEMA_VERSION,
                    requirements_data=grounded_reqs.model_dump(mode="json"),
                    provider=jd_provider,
                    model=jd_model,
                    prompt_version=JD_PROMPT_VERSION,
                    source_checksum=desc_checksum,
                    warnings=grounded_reqs.warnings,
                )
                req_rec_id = req_rec.id
            else:
                req_rec_id = cached_req_id

            if jd_usage is not None:
                cp_repo.record_ai_usage_log(
                    save_s,
                    user_id=user.id,
                    operation_type="job_description_extraction",
                    provider=jd_provider,
                    model=jd_model,
                    prompt_version=JD_PROMPT_VERSION,
                    request_status="succeeded",
                    input_tokens=jd_usage.input_tokens,
                    output_tokens=jd_usage.output_tokens,
                    latency_ms=jd_usage.latency_ms,
                    retry_count=jd_retries,
                )

            if match_usage is not None:
                cp_repo.record_ai_usage_log(
                    save_s,
                    user_id=user.id,
                    operation_type="candidate_job_matching",
                    provider=jd_provider,
                    model=jd_model,
                    prompt_version=MATCHING_PROMPT_VERSION,
                    request_status="succeeded",
                    input_tokens=match_usage.input_tokens,
                    output_tokens=match_usage.output_tokens,
                    latency_ms=match_usage.latency_ms,
                    retry_count=match_retries,
                )

            saved = analysis_repo.create_analysis(
                save_s,
                user_id=user.id,
                resume_id=resume_id,
                candidate_profile_id=profile_id,
                target_job_id=target_job_id,
                job_requirements_id=req_rec_id,
                candidate_profile_snapshot=profile_snapshot,
                source_fingerprint=fingerprint,
                analysis_status=analysis_status,
                matching_version=MATCHING_VERSION,
                scoring_version=SCORING_VERSION,
                component_scores=score_bundle["component_scores"],
                default_weights=score_bundle["default_weights"],
                effective_weights=score_bundle["effective_weights"],
                overall_score=score_bundle["overall_score"],
                interpretation=score_bundle["interpretation"],
                assessment_coverage={
                    **score_bundle["assessment_coverage"],
                    "component_details": score_bundle["component_details"],
                },
                match_results=[m.model_dump(mode="json") for m in match_results],
                gap_analysis=score_bundle["gap_analysis"],
                improvement_opportunities=score_bundle["improvement_opportunities"],
                warnings=all_warnings[:50],
            )
            bundle = analysis_repo.get_analysis_bundle(save_s, user.id, saved.id)
            assert bundle is not None
            return _to_response(*bundle)
    finally:
        _release_slot(user.id, resume_id, desc_checksum)


def reanalyze_existing(
    *,
    settings: Settings,
    session_factory: sessionmaker,
    user: AuthenticatedUser,
    analysis_id: UUID,
    consent_external_ai: bool,
    allow_fallback: bool = False,
) -> AnalysisResponse:
    with _session_for_user(session_factory, user.id) as session:
        bundle = analysis_repo.get_analysis_bundle(session, user.id, analysis_id)
        if bundle is None:
            raise ApiError(404, "analysis_not_found", "Analysis not found.")
        analysis, target_job, _job_req, _resume = bundle
        resume_id = analysis.resume_id
        role_title = target_job.role_title
        company_name = target_job.company_name
        location = target_job.location
        job_description = target_job.job_description

    return run_job_analysis(
        settings=settings,
        session_factory=session_factory,
        user=user,
        resume_id=resume_id,
        role_title=role_title,
        company_name=company_name,
        location=location,
        job_description=job_description,
        consent_external_ai=consent_external_ai,
        allow_fallback=allow_fallback,
        force_reanalyze=True,
    )
