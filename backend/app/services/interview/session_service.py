from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.exceptions import AIProviderError
from app.ai.schemas.interview import InterviewConfiguration, PracticeMode, VoicePreferences
from app.core.errors import ApiError
from app.core.settings import Settings
from app.models.interview import (
    InterviewAdaptiveDecision,
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
)
from app.repositories import candidate_profiles as cp_repo
from app.repositories import interviews as iv_repo
from app.schemas.interview import (
    AdaptiveDecisionSummary,
    AnswerInputMetadata,
    InterviewCompleteRequest,
    InterviewCompletionSummaryResponse,
    InterviewSessionDetailResponse,
    InterviewSessionListResponse,
    InterviewSessionSummaryResponse,
    PublicInterviewQuestionResponse,
)
from app.services.interview.context_builder import build_interview_context_snapshot
from app.services.interview.planner import build_interview_plan
from app.services.interview.question_generator import (
    generate_interview_questions,
    map_interview_ai_error,
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def serialize_public_question(
    q: InterviewQuestion,
    ans: InterviewAnswer | None,
) -> PublicInterviewQuestionResponse:
    est = int((q.generation_metadata or {}).get("estimated_answer_duration_seconds", 180))
    raw_meta = dict(getattr(ans, "input_metadata", None) or {}) if ans else {}
    safe_meta = AnswerInputMetadata(
        transcription_provider=raw_meta.get("transcription_provider"),
        transcription_model=raw_meta.get("transcription_model"),
        audio_duration_seconds=raw_meta.get("audio_duration_seconds"),
        transcript_edited=bool(raw_meta.get("transcript_edited", False)),
    )
    return PublicInterviewQuestionResponse(
        id=q.id,
        session_id=q.session_id,
        sequence_number=q.sequence_number,
        question_text=q.question_text,
        category=q.category,  # type: ignore[arg-type]
        difficulty=q.difficulty,
        topic=q.topic,
        parent_question_id=q.parent_question_id,
        is_followup=q.is_followup,
        estimated_answer_duration_seconds=est,
        answer_text=ans.answer_text if ans else "",
        answer_status=ans.answer_status if ans else "unanswered",  # type: ignore[arg-type]
        input_mode=(getattr(ans, "input_mode", None) or "typed"),  # type: ignore[arg-type]
        input_metadata=safe_meta,
        answer_revision=ans.revision if ans else 1,
        submitted_at=ans.submitted_at if ans else None,
        created_at=q.created_at,
    )


def serialize_session_summary(iv_session: InterviewSession) -> InterviewSessionSummaryResponse:
    cfg = iv_session.configuration or {}
    return InterviewSessionSummaryResponse(
        id=iv_session.id,
        context_type=iv_session.context_type,  # type: ignore[arg-type]
        target_role=iv_session.target_role,
        company=iv_session.company,
        interview_type=cfg.get("interview_type", "mixed"),
        difficulty=cfg.get("difficulty", "intermediate"),
        practice_mode=cfg.get("practice_mode", "self_paced"),
        status=iv_session.status,  # type: ignore[arg-type]
        primary_question_count=iv_session.primary_question_count,
        followup_count=iv_session.followup_count,
        answered_count=iv_session.answered_count,
        skipped_count=iv_session.skipped_count,
        estimated_duration_minutes=iv_session.primary_question_count * 3,
        active_duration_seconds=iv_session.active_duration_seconds,
        revision=iv_session.revision,
        started_at=iv_session.started_at,
        completed_at=iv_session.completed_at,
        created_at=iv_session.created_at,
        updated_at=iv_session.updated_at,
    )


def serialize_session_detail(
    iv_session: InterviewSession,
    questions: list[InterviewQuestion],
    answers_by_q: dict[UUID, InterviewAnswer],
    adaptive_decisions: list[InterviewAdaptiveDecision] | None = None,
) -> InterviewSessionDetailResponse:
    cfg = iv_session.configuration or {}
    summary = serialize_session_summary(iv_session)
    voice_prefs = VoicePreferences.model_validate(cfg.get("voice_preferences") or {})
    default_diff = (
        "intermediate"
        if cfg.get("difficulty") == "adaptive"
        else str(cfg.get("difficulty", "intermediate"))
    )
    return InterviewSessionDetailResponse(
        **summary.model_dump(),
        candidate_profile_id=iv_session.candidate_profile_id,
        analysis_id=iv_session.analysis_id,
        resume_version_id=iv_session.resume_version_id,
        focus_topic=cfg.get("focus_topic"),
        current_difficulty=str(cfg.get("current_difficulty") or default_diff),
        adaptive_followups_enabled=bool(cfg.get("adaptive_followups_enabled", True)),
        max_followups=int(cfg.get("max_followups", 3)),
        voice_preferences=voice_prefs,
        current_question_id=iv_session.current_question_id,
        warnings=list(iv_session.warnings or []),
        adaptive_decisions=[
            AdaptiveDecisionSummary(
                id=d.id,
                triggering_answer_id=d.triggering_answer_id,
                policy_version=d.policy_version,
                recent_average_score=d.recent_average_score,
                previous_difficulty=d.previous_difficulty,
                new_difficulty=d.new_difficulty,
                reason_code=d.reason_code,
                affected_question_id=d.affected_question_id,
                application_status=d.application_status,
                created_at=d.created_at,
            )
            for d in (adaptive_decisions or [])
        ],
        questions=[serialize_public_question(q, answers_by_q.get(q.id)) for q in questions],
    )


def create_interview_session(
    session: Session,
    *,
    user_id: UUID,
    config: InterviewConfiguration,
    settings: Settings,
    allow_fallback: bool = False,
) -> InterviewSessionDetailResponse:
    if not config.external_processing_consent:
        raise ApiError(
            400,
            "external_ai_consent_required",
            "Explicit consent is required before generating AI mock interview questions.",
        )

    (
        snapshot,
        target_role,
        company,
        cp_id,
        analysis_id,
        rv_id,
        fingerprint,
    ) = build_interview_context_snapshot(
        session,
        user_id=user_id,
        config=config,
    )

    cp_data = snapshot.get("candidate_profile") or {}
    has_projects = bool(cp_data.get("projects"))
    has_profile = snapshot.get("candidate_profile") is not None

    if config.interview_type == "project_based" and not has_projects:
        raise ApiError(
            422,
            "projects_required_for_interview_type",
            "Project-based interview requires at least one project in your candidate profile.",
        )

    plan = build_interview_plan(
        context_type=config.context_type,
        interview_type=config.interview_type,
        difficulty=config.difficulty,
        primary_question_count=config.primary_question_count,
        has_projects=has_projects,
        has_candidate_profile=has_profile,
        focus_topics=list(snapshot.get("focus_topics", [])),
        gap_topics=list(snapshot.get("gap_topics", [])),
    )

    try:
        gen_out = generate_interview_questions(
            plan=plan,
            context_snapshot=snapshot,
            settings=settings,
            allow_fallback=allow_fallback,
        )
    except AIProviderError as exc:
        err_provider = getattr(exc, "provider", None) or settings.ai_provider
        cp_repo.record_ai_usage_log(
            session,
            user_id=user_id,
            operation_type="interview_question_generation",
            provider=err_provider,
            model=settings.groq_model if err_provider == "groq" else settings.gemini_model,
            prompt_version="interview_question_generation_v1",
            request_status="failed",
            error_category=exc.code,
        )
        session.commit()
        raise map_interview_ai_error(exc) from exc

    q_payloads = [
        {
            "sequence_number": q.sequence_number,
            "question_text": q.question_text,
            "category": q.category,
            "difficulty": q.difficulty,
            "topic": q.topic,
            "source_references": {
                "source_type": q.source_type,
                "candidate_evidence_references": [
                    ev.model_dump(mode="json") for ev in q.candidate_evidence_references
                ],
                "job_requirement_references": q.job_requirement_references,
            },
            "expected_concepts": q.expected_concepts,
            "evaluation_criteria": q.evaluation_criteria,
            "is_followup": False,
            "generation_metadata": {
                "question_intent": q.question_intent,
                "followup_eligible": q.followup_eligible,
                "estimated_answer_duration_seconds": q.estimated_answer_duration_seconds,
                "prompt_version": gen_out.prompt_version,
            },
        }
        for q in gen_out.questions
    ]

    iv_session, questions, answers = iv_repo.create_interview_session_with_questions(
        session,
        user_id=user_id,
        candidate_profile_id=cp_id,
        analysis_id=analysis_id,
        resume_version_id=rv_id,
        context_type=config.context_type,
        context_snapshot=snapshot,
        source_fingerprint=fingerprint,
        target_role=target_role,
        company=company,
        configuration=config.model_dump(mode="json"),
        primary_question_count=config.primary_question_count,
        provider=gen_out.provider,
        model=gen_out.model,
        prompt_version=gen_out.prompt_version,
        warnings=gen_out.warnings,
        questions_payloads=q_payloads,
    )

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="interview_question_generation",
        provider=gen_out.provider,
        model=gen_out.model,
        prompt_version=gen_out.prompt_version,
        request_status="succeeded",
        input_tokens=gen_out.usage.input_tokens,
        output_tokens=gen_out.usage.output_tokens,
        latency_ms=gen_out.usage.latency_ms,
        retry_count=gen_out.retry_count,
    )
    answers_by_q = {a.question_id: a for a in answers}
    response = serialize_session_detail(iv_session, questions, answers_by_q)
    session.commit()
    return response


def list_user_sessions(
    session: Session,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
    status_filter: str | None = None,
) -> InterviewSessionListResponse:
    rows, total = iv_repo.list_sessions_for_user(
        session, user_id, limit=limit, offset=offset, status_filter=status_filter
    )
    return InterviewSessionListResponse(
        items=[serialize_session_summary(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_session_detail(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> InterviewSessionDetailResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    decisions = (
        iv_repo.list_adaptive_decisions_for_session(session, user_id, session_id)
        if (iv_session.configuration or {}).get("difficulty") == "adaptive"
        else []
    )
    return serialize_session_detail(iv_session, questions, answers_by_q, decisions)


def start_session(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> InterviewSessionDetailResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle

    if iv_session.status == "completed":
        raise ApiError(
            409,
            "invalid_session_state",
            "Completed interview sessions cannot be restarted.",
        )
    if iv_session.status == "in_progress":
        return serialize_session_detail(iv_session, questions, answers_by_q)
    if iv_session.status not in ("ready", "paused"):
        raise ApiError(
            409,
            "invalid_session_state",
            f"Cannot start interview from status '{iv_session.status}'.",
        )

    now = iv_repo.utc_now()
    if iv_session.started_at is None:
        iv_session.started_at = now
    iv_session.resumed_at = now
    iv_session.status = "in_progress"
    iv_session.revision += 1
    if hasattr(session, "flush"):
        session.flush()
    response = serialize_session_detail(iv_session, questions, answers_by_q)
    session.commit()
    return response


def pause_session(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> InterviewSessionDetailResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle

    if iv_session.status == "paused":
        return serialize_session_detail(iv_session, questions, answers_by_q)
    if iv_session.status != "in_progress":
        raise ApiError(
            409,
            "invalid_session_state",
            f"Cannot pause interview from status '{iv_session.status}'.",
        )

    now = iv_repo.utc_now()
    anchor = iv_session.resumed_at or iv_session.started_at
    if anchor is not None:
        delta = max(0, int((now - _ensure_utc(anchor)).total_seconds()))
        iv_session.active_duration_seconds += delta
    iv_session.paused_at = now
    iv_session.status = "paused"
    iv_session.revision += 1
    if hasattr(session, "flush"):
        session.flush()
    response = serialize_session_detail(iv_session, questions, answers_by_q)
    session.commit()
    return response


def resume_session(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> InterviewSessionDetailResponse:
    return start_session(session, user_id=user_id, session_id=session_id)


def complete_session(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    payload: InterviewCompleteRequest,
) -> InterviewCompletionSummaryResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle

    if iv_session.status not in ("ready", "in_progress", "paused", "completed"):
        raise ApiError(
            409,
            "invalid_session_state",
            f"Cannot complete interview from status '{iv_session.status}'.",
        )

    unanswered = [
        q
        for q in questions
        if (answers_by_q.get(q.id) is None)
        or answers_by_q[q.id].answer_status in ("unanswered", "draft")
    ]
    if iv_session.status != "completed" and unanswered and not payload.confirm_early_completion:
        raise ApiError(
            422,
            "unanswered_questions_remaining",
            f"{len(unanswered)} question(s) are still unanswered. "
            "Confirm early completion to finish anyway.",
        )

    if iv_session.status != "completed":
        now = iv_repo.utc_now()
        if iv_session.status == "in_progress":
            anchor = iv_session.resumed_at or iv_session.started_at
            if anchor is not None:
                iv_session.active_duration_seconds += max(
                    0, int((now - _ensure_utc(anchor)).total_seconds())
                )
        for q in unanswered:
            ans = answers_by_q.get(q.id)
            if ans is not None and ans.answer_status in ("unanswered", "draft"):
                ans.answer_status = "skipped"
        iv_session.answered_count = sum(
            1 for a in answers_by_q.values() if a.answer_status == "submitted"
        )
        iv_session.skipped_count = sum(
            1 for a in answers_by_q.values() if a.answer_status == "skipped"
        )
        iv_session.completed_at = now
        iv_session.status = "completed"
        iv_session.revision += 1
        if hasattr(session, "flush"):
            session.flush()

    summary = _build_completion_summary(iv_session, questions, answers_by_q)
    session.commit()
    return summary


def get_session_summary(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> InterviewCompletionSummaryResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    return _build_completion_summary(iv_session, questions, answers_by_q)


def _build_completion_summary(
    iv_session: InterviewSession,
    questions: list[InterviewQuestion],
    answers_by_q: dict[UUID, InterviewAnswer],
) -> InterviewCompletionSummaryResponse:
    cfg = iv_session.configuration or {}
    primary_total = sum(1 for q in questions if not q.is_followup)
    followup_total = sum(1 for q in questions if q.is_followup)
    answered_total = sum(
        1
        for q in questions
        if answers_by_q.get(q.id) and answers_by_q[q.id].answer_status == "submitted"
    )
    skipped_total = sum(
        1
        for q in questions
        if answers_by_q.get(q.id) and answers_by_q[q.id].answer_status == "skipped"
    )
    unanswered_total = len(questions) - answered_total - skipped_total
    categories = list(dict.fromkeys(q.category for q in questions))

    return InterviewCompletionSummaryResponse(
        session_id=iv_session.id,
        target_role=iv_session.target_role,
        company=iv_session.company,
        context_type=iv_session.context_type,  # type: ignore[arg-type]
        interview_type=cfg.get("interview_type", "mixed"),
        difficulty=cfg.get("difficulty", "intermediate"),
        practice_mode=cfg.get("practice_mode", "self_paced"),
        status=iv_session.status,  # type: ignore[arg-type]
        total_questions=len(questions),
        primary_questions=primary_total,
        followup_questions=followup_total,
        answered_questions=answered_total,
        skipped_questions=skipped_total,
        unanswered_questions=unanswered_total,
        active_duration_seconds=iv_session.active_duration_seconds,
        estimated_duration_minutes=iv_session.primary_question_count * 3,
        categories_covered=categories,
        completed_at=iv_session.completed_at,
        questions_and_answers=[
            serialize_public_question(q, answers_by_q.get(q.id)) for q in questions
        ],
    )


def delete_session(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> None:
    deleted = iv_repo.delete_session_for_user(session, user_id, session_id)
    if not deleted:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    session.commit()


def get_practice_mode(iv_session: InterviewSession) -> PracticeMode:
    return (iv_session.configuration or {}).get("practice_mode", "self_paced")


def get_evaluation_input_bundle(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> dict:
    """Internal M9 integration contract returning full context, hidden criteria, and answers."""
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    return {
        "session_id": iv_session.id,
        "status": iv_session.status,
        "context_type": iv_session.context_type,
        "target_role": iv_session.target_role,
        "company": iv_session.company,
        "context_snapshot": iv_session.context_snapshot,
        "items": [
            {
                "question_id": q.id,
                "sequence_number": q.sequence_number,
                "question_text": q.question_text,
                "category": q.category,
                "difficulty": q.difficulty,
                "topic": q.topic,
                "is_followup": q.is_followup,
                "parent_question_id": q.parent_question_id,
                "source_references": q.source_references,
                "expected_concepts": q.expected_concepts,
                "evaluation_criteria": q.evaluation_criteria,
                "answer_text": answers_by_q[q.id].answer_text if q.id in answers_by_q else "",
                "answer_status": (
                    answers_by_q[q.id].answer_status if q.id in answers_by_q else "unanswered"
                ),
            }
            for q in questions
        ],
    }
