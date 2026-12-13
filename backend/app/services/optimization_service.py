import hashlib
import json
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.exceptions import AIProviderError
from app.ai.prompts.resume_optimization_v1 import (
    PROMPT_VERSION as OPTIMIZATION_PROMPT_VERSION,
)
from app.ai.prompts.resume_optimization_v1 import (
    SYSTEM_INSTRUCTIONS as OPTIMIZATION_SYSTEM_INSTRUCTIONS,
)
from app.ai.prompts.resume_optimization_v1 import build_optimization_user_prompt
from app.ai.providers.base import StructuredGenerationRequest
from app.ai.schemas.candidate_profile import CandidateProfileData
from app.ai.schemas.job_analysis import SCORING_VERSION, JobRequirementsData
from app.ai.schemas.optimization import (
    RESUME_DOCUMENT_SCHEMA_VERSION,
    OptimizationGenerationBatch,
    ResumeDocumentData,
)
from app.ai.service import AIService
from app.core.errors import ApiError
from app.core.settings import Settings
from app.models.job_analysis import Analysis, TargetJob
from app.models.optimization import OptimizationRecommendation, OptimizationSession, ResumeVersion
from app.models.resume import Resume
from app.repositories import analyses as analysis_repo
from app.repositories import candidate_profiles as cp_repo
from app.repositories import optimizations as opt_repo
from app.repositories import resumes as resume_repo
from app.schemas.optimization import (
    OptimizationDraftResponse,
    OptimizationGenerateRequest,
    OptimizationRecommendationResponse,
    OptimizationSessionListResponse,
    OptimizationSessionResponse,
    OptimizationSessionSummaryResponse,
    RecommendationRegenerateRequest,
    RecommendationReviewRequest,
    ResumeVersionListResponse,
    ResumeVersionResponse,
    ResumeVersionSummaryResponse,
    SaveResumeVersionRequest,
    ScoreComparisonResponse,
    ScoreSnapshotPayload,
)
from app.schemas.resume import DetectedSection
from app.services.document_transformer import (
    apply_accepted_recommendations,
    build_baseline_document,
    render_document_to_text,
    sanitize_document_for_ai,
)
from app.services.matching_engine import run_hybrid_matching
from app.services.optimization_validator import validate_recommendations_batch
from app.services.scoring_engine import compute_rolefit_score


def _compute_source_fingerprint(
    *,
    analysis_id: UUID,
    resume_checksum: str,
    profile_updated_at: str | None,
) -> str:
    raw = f"{analysis_id}:{resume_checksum}:{profile_updated_at or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _extract_requirement_ids_and_summary(
    requirements: JobRequirementsData,
) -> tuple[set[str], list[dict]]:
    all_reqs = [
        *requirements.required_technical_skills,
        *requirements.preferred_technical_skills,
        *requirements.required_soft_skills,
        *requirements.preferred_soft_skills,
        *requirements.experience_requirements,
        *requirements.education_requirements,
        *requirements.certifications,
        *requirements.responsibilities,
        *requirements.domain_knowledge,
        *requirements.other_requirements,
    ]
    ids = {r.id for r in all_reqs if r.id}
    summary = [
        {
            "id": r.id,
            "description": r.description,
            "category": r.category,
            "priority": r.priority,
        }
        for r in all_reqs[:60]
    ]
    return ids, summary


def _score_snapshot_from_analysis(analysis: Analysis) -> ScoreSnapshotPayload:
    comp = analysis.component_scores or {}
    gap = analysis.gap_analysis or {}
    return ScoreSnapshotPayload(
        overall_rolefit_score=analysis.overall_score,
        scoring_version=analysis.scoring_version or SCORING_VERSION,
        skills_score=comp.get("skills"),
        experience_score=comp.get("experience"),
        keyword_score=comp.get("keywords"),
        ats_readability_score=comp.get("ats_readability"),
        ats_is_provisional=False,
        effective_weights=analysis.effective_weights or {},
        matched_count=len(gap.get("matched", [])),
        partial_count=len(gap.get("partial_match", [])),
        underrepresented_count=len(gap.get("underrepresented", [])),
        not_evidenced_count=len(gap.get("not_evidenced", [])),
        note="Baseline score from immutable analysis snapshot.",
    )


def _project_document_to_profile(
    doc: ResumeDocumentData,
    base_profile: CandidateProfileData,
) -> CandidateProfileData:
    """Create a CandidateProfileData view from current_document for comparable scoring."""
    from app.ai.schemas.candidate_profile import (
        ExperienceEntry,
        ProjectEntry,
        TechnicalSkill,
    )

    return CandidateProfileData(
        schema_version=base_profile.schema_version,
        professional_summary=doc.professional_summary,
        technical_skills=[
            TechnicalSkill(
                name=s.name,
                category=s.category,
                evidence_references=s.evidence_references,
            )
            for s in doc.technical_skills
        ],
        soft_skills=[s.text for s in doc.soft_skills],
        education=base_profile.education,
        work_experience=[
            ExperienceEntry(
                organization=e.organization,
                job_title=e.job_title,
                start_date=e.start_date,
                end_date=e.end_date,
                description=e.description,
                responsibilities=e.responsibilities,
                technologies=e.technologies,
                achievements=e.achievements,
                evidence_references=e.evidence_references,
            )
            for e in doc.work_experience
        ],
        internships=[
            ExperienceEntry(
                organization=e.organization,
                job_title=e.job_title,
                start_date=e.start_date,
                end_date=e.end_date,
                description=e.description,
                responsibilities=e.responsibilities,
                technologies=e.technologies,
                achievements=e.achievements,
                evidence_references=e.evidence_references,
            )
            for e in doc.internships
        ],
        projects=[
            ProjectEntry(
                title=p.title,
                description=p.description,
                technologies=p.technologies,
                responsibilities=p.responsibilities,
                outcomes=p.outcomes,
                links=p.links,
                evidence_references=p.evidence_references,
            )
            for p in doc.projects
        ],
        certifications=base_profile.certifications,
        achievements=[a.text for a in doc.achievements],
        publications=[p.text for p in doc.publications],
        languages=[lang.text for lang in doc.languages],
        additional_information=base_profile.additional_information,
        warnings=base_profile.warnings,
    )


def _map_ai_error(exc: AIProviderError) -> ApiError:
    status_map = {
        "ai_not_configured": 503,
        "invalid_credentials": 503,
        "model_unavailable": 503,
        "rate_limit_exceeded": 429,
        "provider_timeout": 504,
        "provider_unavailable": 503,
        "invalid_structured_response": 502,
        "input_too_large": 422,
    }
    return ApiError(
        status_map.get(exc.code, 502),
        exc.code,
        exc.message,
    )


def _serialize_session(
    session: Session,
    *,
    user_id: UUID,
    opt_session: OptimizationSession,
    recs: list[OptimizationRecommendation],
    analysis: Analysis,
    target_job: TargetJob,
    resume: Resume,
) -> OptimizationSessionResponse:
    current_profile = cp_repo.get_candidate_profile_by_resume(session, user_id, resume.id)
    profile_changed = bool(
        current_profile is not None
        and current_profile.updated_at is not None
        and analysis.created_at is not None
        and current_profile.updated_at > analysis.created_at
    )
    comp = (
        ScoreComparisonResponse.model_validate(opt_session.comparison_score_snapshot)
        if opt_session.comparison_score_snapshot
        else None
    )
    return OptimizationSessionResponse(
        id=opt_session.id,
        analysis_id=opt_session.analysis_id,
        resume_id=opt_session.resume_id,
        candidate_profile_id=opt_session.candidate_profile_id,
        target_role=target_job.role_title,
        company_name=target_job.company_name,
        resume_display_name=resume.display_name,
        profile_changed_since_analysis=profile_changed,
        source_fingerprint=opt_session.source_fingerprint,
        baseline_document=ResumeDocumentData.model_validate(opt_session.baseline_document),
        current_document=ResumeDocumentData.model_validate(opt_session.current_document),
        schema_version=opt_session.schema_version,
        generation_status=opt_session.generation_status,
        review_status=opt_session.review_status,
        provider=opt_session.provider,
        model=opt_session.model,
        prompt_version=opt_session.prompt_version,
        baseline_score_snapshot=ScoreSnapshotPayload.model_validate(
            opt_session.baseline_score_snapshot
        ),
        comparison_score_snapshot=comp,
        revision=opt_session.revision,
        warnings=list(opt_session.warnings or []),
        recommendations=[OptimizationRecommendationResponse.model_validate(r) for r in recs],
        created_at=opt_session.created_at,
        updated_at=opt_session.updated_at,
    )


def generate_optimization_session(
    session: Session,
    *,
    user_id: UUID,
    analysis_id: UUID,
    payload: OptimizationGenerateRequest,
    settings: Settings,
) -> OptimizationSessionResponse:
    if not payload.consent_external_ai:
        raise ApiError(
            400,
            "external_ai_consent_required",
            "Explicit consent is required before sending resume and job data to the AI provider.",
        )

    bundle = analysis_repo.get_analysis_bundle(session, user_id, analysis_id)
    if bundle is None:
        raise ApiError(404, "analysis_not_found", "Analysis was not found.")
    analysis, target_job, job_req_record, resume = bundle

    ext_pair = resume_repo.get_extraction_for_user(session, user_id, resume.id)
    if ext_pair is None:
        raise ApiError(422, "resume_extraction_missing", "Resume extraction data is unavailable.")
    _res, extraction = ext_pair

    profile_row = cp_repo.get_candidate_profile_by_resume(session, user_id, resume.id)
    if profile_row is None:
        raise ApiError(
            422,
            "candidate_profile_required",
            "A candidate profile is required before optimizing this resume.",
        )

    profile_snapshot = CandidateProfileData.model_validate(analysis.candidate_profile_snapshot)
    detected_sections = [
        DetectedSection.model_validate(s) for s in (extraction.detected_sections or [])
    ]
    baseline_doc = build_baseline_document(
        detected_sections=detected_sections,
        profile=profile_snapshot,
    )
    requirements = JobRequirementsData.model_validate(job_req_record.requirements_data)
    req_ids, req_summary = _extract_requirement_ids_and_summary(requirements)

    gap_items: list[dict] = []
    for bucket in ("not_evidenced", "partial_match", "underrepresented"):
        for item in (analysis.gap_analysis or {}).get(bucket, [])[:15]:
            gap_items.append(
                {
                    "bucket": bucket,
                    "requirement_id": item.get("requirement_id"),
                    "description": item.get("description"),
                    "priority": item.get("priority"),
                    "explanation": item.get("explanation"),
                }
            )

    comp_details = (analysis.assessment_coverage or {}).get("component_details", {})
    kw_details = (comp_details or {}).get("keywords", {})
    keyword_opportunities = list(kw_details.get("supported_but_absent", []))[:20]

    sanitized_doc = sanitize_document_for_ai(baseline_doc)
    user_prompt = build_optimization_user_prompt(
        target_role=target_job.role_title,
        company_name=target_job.company_name,
        baseline_document_sanitized=sanitized_doc,
        requirements_summary=req_summary,
        match_gaps=gap_items,
        keyword_opportunities=keyword_opportunities,
        single_target_instruction=payload.focus_note,
    )
    if len(user_prompt) > settings.ai_max_input_chars:
        raise ApiError(
            422,
            "input_too_large",
            "Optimization context exceeds the maximum allowed prompt size.",
        )

    ai_service = AIService(settings)
    try:
        outcome = ai_service.generate_structured(
            StructuredGenerationRequest(
                system_instructions=OPTIMIZATION_SYSTEM_INSTRUCTIONS,
                user_prompt=user_prompt,
                response_schema=OptimizationGenerationBatch,
                schema_name="OptimizationGenerationBatch",
                temperature=0.1,
                max_output_tokens=min(settings.ai_max_output_tokens, 4096),
                timeout_seconds=float(settings.ai_timeout_seconds),
            ),
            allow_fallback=payload.allow_fallback,
        )
    except AIProviderError as exc:
        err_provider = getattr(exc, "provider", None) or settings.ai_provider
        cp_repo.record_ai_usage_log(
            session,
            user_id=user_id,
            operation_type="resume_optimization",
            provider=err_provider,
            model=settings.groq_model if err_provider == "groq" else settings.gemini_model,
            prompt_version=OPTIMIZATION_PROMPT_VERSION,
            request_status="failed",
            error_category=exc.code,
        )
        session.commit()
        raise _map_ai_error(exc) from exc

    batch = OptimizationGenerationBatch.model_validate(outcome.result.parsed)
    validated = validate_recommendations_batch(
        drafts=batch.recommendations,
        baseline_document=baseline_doc,
        profile=profile_snapshot,
        normalized_resume_text=extraction.normalized_text or "",
        requirement_ids=req_ids,
    )

    rec_payloads = [
        {
            "category": item.draft.category,
            "priority": item.draft.priority,
            "target_section_id": item.draft.target_section_id,
            "target_entry_id": item.draft.target_entry_id,
            "operation_type": item.draft.operation_type,
            "original_content": item.draft.original_content,
            "suggested_content": item.draft.suggested_content,
            "rationale": item.draft.rationale,
            "candidate_evidence_references": [
                ev.model_dump(mode="json") for ev in item.draft.candidate_evidence_references
            ],
            "job_requirement_references": item.valid_requirement_ids,
            "factual_claims": item.draft.factual_claims,
            "validation_status": item.validation_status,
            "validation_warnings": item.validation_warnings,
            "review_status": "pending",
        }
        for item in validated
    ]

    rejected_count = sum(
        1 for item in validated if item.validation_status == "rejected_unsupported"
    )
    session_warnings = list(batch.warnings)
    if rejected_count:
        session_warnings.append(
            f"{rejected_count} recommendation(s) were flagged as unsupported by "
            "factual validation and cannot be applied."
        )

    baseline_snapshot = _score_snapshot_from_analysis(analysis)
    baseline_doc_dict = baseline_doc.model_dump(mode="json")
    fingerprint = _compute_source_fingerprint(
        analysis_id=analysis.id,
        resume_checksum=resume.checksum,
        profile_updated_at=profile_row.updated_at.isoformat() if profile_row.updated_at else None,
    )

    opt_session, recs = opt_repo.create_optimization_session(
        session,
        user_id=user_id,
        analysis_id=analysis.id,
        resume_id=resume.id,
        candidate_profile_id=profile_row.id,
        source_fingerprint=fingerprint,
        baseline_document=baseline_doc_dict,
        current_document=baseline_doc_dict,
        schema_version=RESUME_DOCUMENT_SCHEMA_VERSION,
        generation_status="completed_with_warnings" if session_warnings else "completed",
        provider=outcome.result.provider,
        model=outcome.result.model,
        prompt_version=OPTIMIZATION_PROMPT_VERSION,
        baseline_score_snapshot=baseline_snapshot.model_dump(mode="json"),
        warnings=session_warnings,
        recommendations_payloads=rec_payloads,
    )

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="resume_optimization",
        provider=outcome.result.provider,
        model=outcome.result.model,
        prompt_version=OPTIMIZATION_PROMPT_VERSION,
        request_status="succeeded",
        input_tokens=outcome.result.usage.input_tokens,
        output_tokens=outcome.result.usage.output_tokens,
        latency_ms=outcome.result.usage.latency_ms,
        retry_count=outcome.retry_count,
    )
    if hasattr(session, "flush"):
        session.flush()
    response = _serialize_session(
        session,
        user_id=user_id,
        opt_session=opt_session,
        recs=recs,
        analysis=analysis,
        target_job=target_job,
        resume=resume,
    )
    session.commit()
    return response


def list_user_optimizations(
    session: Session,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> OptimizationSessionListResponse:
    rows, total = opt_repo.list_optimization_sessions_for_user(
        session, user_id, limit=limit, offset=offset
    )
    items = []
    for opt_session, target_job, resume, rec_total, accepted_total in rows:
        base_score = (opt_session.baseline_score_snapshot or {}).get("overall_rolefit_score")
        draft_score = None
        if opt_session.comparison_score_snapshot:
            draft_score = opt_session.comparison_score_snapshot.get("draft", {}).get(
                "overall_rolefit_score"
            )
        items.append(
            OptimizationSessionSummaryResponse(
                id=opt_session.id,
                analysis_id=opt_session.analysis_id,
                resume_id=opt_session.resume_id,
                target_role=target_job.role_title,
                company_name=target_job.company_name,
                resume_display_name=resume.display_name,
                generation_status=opt_session.generation_status,
                review_status=opt_session.review_status,
                revision=opt_session.revision,
                recommendation_count=rec_total,
                accepted_count=accepted_total,
                baseline_overall_score=base_score,
                draft_overall_score=draft_score,
                created_at=opt_session.created_at,
                updated_at=opt_session.updated_at,
            )
        )
    return OptimizationSessionListResponse(items=items, total=total, limit=limit, offset=offset)


def get_optimization_detail(
    session: Session,
    *,
    user_id: UUID,
    optimization_id: UUID,
) -> OptimizationSessionResponse:
    found = opt_repo.get_optimization_session_for_user(session, user_id, optimization_id)
    if found is None:
        raise ApiError(404, "optimization_not_found", "Optimization session was not found.")
    opt_session, recs, analysis, target_job, resume = found
    return _serialize_session(
        session,
        user_id=user_id,
        opt_session=opt_session,
        recs=recs,
        analysis=analysis,
        target_job=target_job,
        resume=resume,
    )


def review_recommendation(
    session: Session,
    *,
    user_id: UUID,
    optimization_id: UUID,
    rec_id: UUID,
    payload: RecommendationReviewRequest,
) -> OptimizationSessionResponse:
    found = opt_repo.get_optimization_session_for_user(session, user_id, optimization_id)
    if found is None:
        raise ApiError(404, "optimization_not_found", "Optimization session was not found.")
    opt_session, recs, analysis, target_job, resume = found

    if payload.expected_revision is not None and payload.expected_revision != opt_session.revision:
        raise ApiError(
            409,
            "optimization_revision_conflict",
            "Optimization session has been modified. Refresh to load the latest revision.",
        )

    target_rec = next((r for r in recs if r.id == rec_id), None)
    if target_rec is None:
        raise ApiError(404, "recommendation_not_found", "Recommendation was not found.")

    if payload.action == "accept":
        if target_rec.validation_status == "rejected_unsupported":
            raise ApiError(
                422,
                "recommendation_unsupported",
                "Unsupported recommendations cannot be accepted without editing.",
            )
        if target_rec.operation_type in ("advisory_only", "request_clarification"):
            raise ApiError(
                422,
                "recommendation_not_applicable",
                "Advisory and clarification items cannot be applied directly to the resume draft.",
            )
        target_rec.review_status = "accepted"
    elif payload.action == "reject":
        target_rec.review_status = "rejected"
    elif payload.action == "reset":
        target_rec.review_status = "pending"
        target_rec.user_edited_content = None
    elif payload.action == "edit":
        if not payload.user_edited_content or not payload.user_edited_content.strip():
            raise ApiError(422, "edited_content_required", "Edited content cannot be empty.")
        if target_rec.operation_type in ("advisory_only", "request_clarification"):
            raise ApiError(
                422,
                "recommendation_not_applicable",
                "Advisory and clarification items cannot be applied directly to the resume draft.",
            )
        target_rec.user_edited_content = payload.user_edited_content.strip()
        target_rec.review_status = "edited"

    baseline_doc = ResumeDocumentData.model_validate(opt_session.baseline_document)
    new_doc, transform_warnings = apply_accepted_recommendations(
        baseline=baseline_doc,
        recommendations=recs,
    )
    opt_session.current_document = new_doc.model_dump(mode="json")
    opt_session.revision += 1
    opt_session.comparison_score_snapshot = None
    has_accepted = any(r.review_status in ("accepted", "edited") for r in recs)
    if opt_session.review_status != "saved":
        opt_session.review_status = "ready_to_save" if has_accepted else "in_review"
    if transform_warnings:
        opt_session.warnings = list(
            dict.fromkeys([*(opt_session.warnings or []), *transform_warnings])
        )

    if hasattr(session, "flush"):
        session.flush()
    session.refresh(opt_session)
    response = _serialize_session(
        session,
        user_id=user_id,
        opt_session=opt_session,
        recs=recs,
        analysis=analysis,
        target_job=target_job,
        resume=resume,
    )
    session.commit()
    return response


def regenerate_recommendation(
    session: Session,
    *,
    user_id: UUID,
    optimization_id: UUID,
    rec_id: UUID,
    payload: RecommendationRegenerateRequest,
    settings: Settings,
) -> OptimizationSessionResponse:
    if not payload.consent_external_ai:
        raise ApiError(
            400,
            "external_ai_consent_required",
            "Explicit consent is required before sending data to the AI provider.",
        )

    found = opt_repo.get_optimization_session_for_user(session, user_id, optimization_id)
    if found is None:
        raise ApiError(404, "optimization_not_found", "Optimization session was not found.")
    opt_session, recs, analysis, target_job, resume = found

    if payload.expected_revision is not None and payload.expected_revision != opt_session.revision:
        raise ApiError(
            409,
            "optimization_revision_conflict",
            "Optimization session has been modified. Refresh to load the latest revision.",
        )

    target_rec = next((r for r in recs if r.id == rec_id), None)
    if target_rec is None:
        raise ApiError(404, "recommendation_not_found", "Recommendation was not found.")

    bundle = analysis_repo.get_analysis_bundle(session, user_id, analysis.id)
    ext_pair = resume_repo.get_extraction_for_user(session, user_id, resume.id)
    if bundle is None or ext_pair is None:
        raise ApiError(404, "analysis_not_found", "Underlying analysis or extraction is missing.")
    _a, _tj, job_req_record, _r = bundle
    _res, extraction = ext_pair

    profile_snapshot = CandidateProfileData.model_validate(analysis.candidate_profile_snapshot)
    baseline_doc = ResumeDocumentData.model_validate(opt_session.baseline_document)
    requirements = JobRequirementsData.model_validate(job_req_record.requirements_data)
    req_ids, req_summary = _extract_requirement_ids_and_summary(requirements)

    instruction = (
        f"Regenerate ONLY 1 replacement recommendation for section '{target_rec.target_section_id}'"
        f"{f' and entry {target_rec.target_entry_id}' if target_rec.target_entry_id else ''}. "
        f"Previous suggestion was: {json.dumps(target_rec.suggested_content)}. "
        f"{f'User note: {payload.instruction}' if payload.instruction else ''}"
    )
    user_prompt = build_optimization_user_prompt(
        target_role=target_job.role_title,
        company_name=target_job.company_name,
        baseline_document_sanitized=sanitize_document_for_ai(baseline_doc),
        requirements_summary=req_summary,
        match_gaps=[],
        keyword_opportunities=[],
        single_target_instruction=instruction,
    )

    try:
        outcome = AIService(settings).generate_structured(
            StructuredGenerationRequest(
                system_instructions=OPTIMIZATION_SYSTEM_INSTRUCTIONS,
                user_prompt=user_prompt,
                response_schema=OptimizationGenerationBatch,
                schema_name="OptimizationGenerationBatch",
                temperature=0.2,
                max_output_tokens=min(settings.ai_max_output_tokens, 2000),
                timeout_seconds=float(settings.ai_timeout_seconds),
            ),
            allow_fallback=payload.allow_fallback,
        )
    except AIProviderError as exc:
        raise _map_ai_error(exc) from exc

    batch = OptimizationGenerationBatch.model_validate(outcome.result.parsed)
    if not batch.recommendations:
        raise ApiError(
            502,
            "invalid_structured_response",
            "The AI provider did not return a replacement recommendation.",
        )

    validated = validate_recommendations_batch(
        drafts=[batch.recommendations[0]],
        baseline_document=baseline_doc,
        profile=profile_snapshot,
        normalized_resume_text=extraction.normalized_text or "",
        requirement_ids=req_ids,
    )[0]

    target_rec.category = validated.draft.category
    target_rec.priority = validated.draft.priority
    target_rec.target_section_id = validated.draft.target_section_id
    target_rec.target_entry_id = validated.draft.target_entry_id
    target_rec.operation_type = validated.draft.operation_type
    target_rec.original_content = validated.draft.original_content
    target_rec.suggested_content = validated.draft.suggested_content
    target_rec.rationale = validated.draft.rationale
    target_rec.candidate_evidence_references = [
        ev.model_dump(mode="json") for ev in validated.draft.candidate_evidence_references
    ]
    target_rec.job_requirement_references = validated.valid_requirement_ids
    target_rec.factual_claims = validated.draft.factual_claims
    target_rec.validation_status = validated.validation_status
    target_rec.validation_warnings = validated.validation_warnings
    target_rec.review_status = "pending"
    target_rec.user_edited_content = None

    new_doc, _warnings = apply_accepted_recommendations(baseline=baseline_doc, recommendations=recs)
    opt_session.current_document = new_doc.model_dump(mode="json")
    opt_session.revision += 1
    opt_session.comparison_score_snapshot = None

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="resume_optimization_regenerate",
        provider=outcome.result.provider,
        model=outcome.result.model,
        prompt_version=OPTIMIZATION_PROMPT_VERSION,
        request_status="succeeded",
        input_tokens=outcome.result.usage.input_tokens,
        output_tokens=outcome.result.usage.output_tokens,
        latency_ms=outcome.result.usage.latency_ms,
        retry_count=outcome.retry_count,
    )
    if hasattr(session, "flush"):
        session.flush()
    response = _serialize_session(
        session,
        user_id=user_id,
        opt_session=opt_session,
        recs=recs,
        analysis=analysis,
        target_job=target_job,
        resume=resume,
    )
    session.commit()
    return response


def get_optimization_draft(
    session: Session,
    *,
    user_id: UUID,
    optimization_id: UUID,
) -> OptimizationDraftResponse:
    found = opt_repo.get_optimization_session_for_user(session, user_id, optimization_id)
    if found is None:
        raise ApiError(404, "optimization_not_found", "Optimization session was not found.")
    opt_session, recs, _analysis, _target_job, _resume = found
    accepted_count = sum(1 for r in recs if r.review_status in ("accepted", "edited"))
    return OptimizationDraftResponse(
        optimization_session_id=opt_session.id,
        revision=opt_session.revision,
        accepted_count=accepted_count,
        baseline_document=ResumeDocumentData.model_validate(opt_session.baseline_document),
        current_document=ResumeDocumentData.model_validate(opt_session.current_document),
        warnings=list(opt_session.warnings or []),
    )


def compare_optimization_scores(
    session: Session,
    *,
    user_id: UUID,
    optimization_id: UUID,
    settings: Settings,
) -> ScoreComparisonResponse:
    found = opt_repo.get_optimization_session_for_user(session, user_id, optimization_id)
    if found is None:
        raise ApiError(404, "optimization_not_found", "Optimization session was not found.")
    opt_session, _recs, analysis, _target_job, resume = found

    bundle = analysis_repo.get_analysis_bundle(session, user_id, analysis.id)
    ext_pair = resume_repo.get_extraction_for_user(session, user_id, resume.id)
    if bundle is None or ext_pair is None:
        raise ApiError(404, "analysis_not_found", "Underlying analysis or extraction is missing.")
    _a, _tj, job_req_record, _r = bundle
    _res, extraction = ext_pair

    baseline_snapshot = ScoreSnapshotPayload.model_validate(opt_session.baseline_score_snapshot)
    current_doc = ResumeDocumentData.model_validate(opt_session.current_document)
    base_profile = CandidateProfileData.model_validate(analysis.candidate_profile_snapshot)
    draft_profile = _project_document_to_profile(current_doc, base_profile)
    draft_text = render_document_to_text(current_doc)
    requirements = JobRequirementsData.model_validate(job_req_record.requirements_data)

    matches, _ai_usage, _retries = run_hybrid_matching(
        profile=draft_profile,
        normalized_resume_text=draft_text,
        requirements=requirements,
        settings=settings,
        use_ai_semantic=False,
    )
    score_result = compute_rolefit_score(
        profile=draft_profile,
        requirements=requirements,
        matches=matches,
        normalized_resume_text=draft_text,
        detected_sections=list(extraction.detected_sections or []),
        extraction_metadata=dict(extraction.extraction_metadata or {}),
        extraction_warnings=list(extraction.warnings or []),
    )

    draft_comp = dict(score_result["component_scores"])
    # Preserve baseline ATS readability score on draft so comparison is strictly apples-to-apples.
    effective_weights = dict(
        baseline_snapshot.effective_weights or score_result["effective_weights"]
    )
    if baseline_snapshot.ats_readability_score is not None:
        draft_comp["ats_readability"] = baseline_snapshot.ats_readability_score

    weighted_sum = 0.0
    weight_total = 0.0
    for key, weight in effective_weights.items():
        val = draft_comp.get(key)
        if val is not None and weight > 0:
            weighted_sum += val * weight
            weight_total += weight
    draft_overall = round(weighted_sum / weight_total, 2) if weight_total > 0 else None

    gap = score_result["gap_analysis"]
    draft_snapshot = ScoreSnapshotPayload(
        overall_rolefit_score=draft_overall,
        scoring_version=score_result["scoring_version"],
        skills_score=draft_comp.get("skills"),
        experience_score=draft_comp.get("experience"),
        keyword_score=draft_comp.get("keywords"),
        ats_readability_score=draft_comp.get("ats_readability"),
        ats_is_provisional=True,
        effective_weights=effective_weights,
        matched_count=len(gap.get("matched", [])),
        partial_count=len(gap.get("partial_match", [])),
        underrepresented_count=len(gap.get("underrepresented", [])),
        not_evidenced_count=len(gap.get("not_evidenced", [])),
        note=(
            "Comparable draft assessment using deterministic matching and identical effective "
            "weights. ATS readability is provisional until M7 document export."
        ),
    )

    def _delta(after: float | None, before: float | None) -> float | None:
        if after is None or before is None:
            return None
        return round(after - before, 2)

    comparison = ScoreComparisonResponse(
        optimization_session_id=opt_session.id,
        revision=opt_session.revision,
        baseline=baseline_snapshot,
        draft=draft_snapshot,
        score_delta=_delta(
            draft_snapshot.overall_rolefit_score, baseline_snapshot.overall_rolefit_score
        ),
        component_deltas={
            "skills": _delta(draft_snapshot.skills_score, baseline_snapshot.skills_score),
            "experience": _delta(
                draft_snapshot.experience_score, baseline_snapshot.experience_score
            ),
            "keywords": _delta(draft_snapshot.keyword_score, baseline_snapshot.keyword_score),
            "ats_readability": _delta(
                draft_snapshot.ats_readability_score, baseline_snapshot.ats_readability_score
            ),
        },
        warnings=[
            "Draft comparison uses deterministic matching; actual hiring "
            "outcomes are not guaranteed."
        ],
    )
    opt_session.comparison_score_snapshot = comparison.model_dump(mode="json")
    session.commit()
    return comparison


def save_resume_version(
    session: Session,
    *,
    user_id: UUID,
    optimization_id: UUID,
    payload: SaveResumeVersionRequest,
) -> ResumeVersionResponse:
    found = opt_repo.get_optimization_session_for_user(session, user_id, optimization_id)
    if found is None:
        raise ApiError(404, "optimization_not_found", "Optimization session was not found.")
    opt_session, recs, analysis, target_job, resume = found

    if payload.expected_revision is not None and payload.expected_revision != opt_session.revision:
        raise ApiError(
            409,
            "optimization_revision_conflict",
            "Optimization session has been modified. Refresh to load the latest revision.",
        )

    accepted_ids = [str(r.id) for r in recs if r.review_status in ("accepted", "edited")]
    version_num = opt_repo.next_resume_version_number(session, user_id, resume.id)

    score_snap: dict | None = opt_session.baseline_score_snapshot
    if opt_session.comparison_score_snapshot and opt_session.comparison_score_snapshot.get("draft"):
        score_snap = opt_session.comparison_score_snapshot["draft"]

    version = opt_repo.create_resume_version(
        session,
        user_id=user_id,
        resume_id=resume.id,
        optimization_session_id=opt_session.id,
        analysis_id=analysis.id,
        version_name=payload.version_name,
        version_number=version_num,
        document_data=opt_session.current_document,
        schema_version=opt_session.schema_version,
        score_snapshot=score_snap,
        accepted_recommendation_ids=accepted_ids,
    )
    opt_session.review_status = "saved"
    response = _serialize_version(version, resume=resume, target_job=target_job)
    session.commit()
    return response


def _serialize_version(
    version: ResumeVersion,
    *,
    resume: Resume | None,
    target_job: TargetJob | None,
) -> ResumeVersionResponse:
    return ResumeVersionResponse(
        id=version.id,
        resume_id=version.resume_id,
        optimization_session_id=version.optimization_session_id,
        analysis_id=version.analysis_id,
        version_name=version.version_name,
        version_number=version.version_number,
        document_data=ResumeDocumentData.model_validate(version.document_data),
        schema_version=version.schema_version,
        score_snapshot=(
            ScoreSnapshotPayload.model_validate(version.score_snapshot)
            if version.score_snapshot
            else None
        ),
        accepted_recommendation_ids=list(version.accepted_recommendation_ids or []),
        resume_display_name=resume.display_name if resume else None,
        target_role=target_job.role_title if target_job else None,
        company_name=target_job.company_name if target_job else None,
        created_at=version.created_at,
        updated_at=version.updated_at,
    )


def list_user_resume_versions(
    session: Session,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> ResumeVersionListResponse:
    rows, total = opt_repo.list_resume_versions_for_user(
        session, user_id, limit=limit, offset=offset
    )
    items = [
        ResumeVersionSummaryResponse(
            id=v.id,
            resume_id=v.resume_id,
            optimization_session_id=v.optimization_session_id,
            analysis_id=v.analysis_id,
            version_name=v.version_name,
            version_number=v.version_number,
            overall_score=(v.score_snapshot or {}).get("overall_rolefit_score"),
            accepted_count=len(v.accepted_recommendation_ids or []),
            resume_display_name=r.display_name if r else None,
            target_role=tj.role_title if tj else None,
            company_name=tj.company_name if tj else None,
            created_at=v.created_at,
            updated_at=v.updated_at,
        )
        for v, r, tj in rows
    ]
    return ResumeVersionListResponse(items=items, total=total, limit=limit, offset=offset)


def get_resume_version_detail(
    session: Session,
    *,
    user_id: UUID,
    version_id: UUID,
) -> ResumeVersionResponse:
    found = opt_repo.get_resume_version_for_user(session, user_id, version_id)
    if found is None:
        raise ApiError(404, "resume_version_not_found", "Saved resume version was not found.")
    version, resume, target_job = found
    return _serialize_version(version, resume=resume, target_job=target_job)


def delete_resume_version(
    session: Session,
    *,
    user_id: UUID,
    version_id: UUID,
) -> None:
    deleted = opt_repo.delete_resume_version_for_user(session, user_id, version_id)
    if not deleted:
        raise ApiError(404, "resume_version_not_found", "Saved resume version was not found.")
    session.commit()
