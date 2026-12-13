from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.exceptions import AIProviderError
from app.core.errors import ApiError
from app.core.settings import Settings
from app.models.interview import InterviewAnswer, InterviewQuestion, InterviewSession
from app.repositories import candidate_profiles as cp_repo
from app.repositories import interviews as iv_repo
from app.schemas.interview import (
    InterviewAnswerSaveRequest,
    InterviewAnswerSubmitRequest,
    InterviewFollowupRequest,
    InterviewSessionDetailResponse,
)
from app.services.interview.adaptive_engine import maybe_apply_adaptive_difficulty
from app.services.interview.followup_generator import generate_adaptive_followup
from app.services.interview.question_generator import map_interview_ai_error
from app.services.interview.session_service import (
    get_practice_mode,
    serialize_session_detail,
)


def _assert_session_mutable(iv_session: InterviewSession) -> None:
    if iv_session.status in ("completed", "abandoned", "generation_failed"):
        raise ApiError(
            409,
            "invalid_session_state",
            f"Interview session cannot be modified when status is '{iv_session.status}'.",
        )


def _apply_input_provenance(
    ans: InterviewAnswer,
    input_mode: str | None,
    input_metadata,
) -> None:
    if input_mode is not None:
        ans.input_mode = input_mode
    if input_metadata is not None:
        meta = dict(ans.input_metadata or {})
        meta_update = input_metadata.model_dump()
        for key in (
            "transcription_provider",
            "transcription_model",
            "audio_duration_seconds",
            "transcript_edited",
        ):
            if meta_update.get(key) is not None:
                meta[key] = meta_update[key]
        ans.input_metadata = meta


def _recalculate_counts_and_advance(
    iv_session: InterviewSession,
    questions: list[InterviewQuestion],
    answers_by_q: dict[UUID, InterviewAnswer],
) -> None:
    iv_session.answered_count = sum(
        1 for a in answers_by_q.values() if a.answer_status == "submitted"
    )
    iv_session.skipped_count = sum(1 for a in answers_by_q.values() if a.answer_status == "skipped")
    next_q = next(
        (
            q
            for q in questions
            if answers_by_q.get(q.id) is None
            or answers_by_q[q.id].answer_status in ("unanswered", "draft")
        ),
        None,
    )
    if next_q is not None:
        iv_session.current_question_id = next_q.id


def save_answer_draft(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    question_id: UUID,
    payload: InterviewAnswerSaveRequest,
) -> InterviewSessionDetailResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    _assert_session_mutable(iv_session)

    ans = answers_by_q.get(question_id)
    if ans is None:
        raise ApiError(
            404, "interview_question_not_found", "Question was not found in this session."
        )

    if payload.expected_revision is not None and payload.expected_revision != ans.revision:
        raise ApiError(
            409,
            "answer_revision_conflict",
            "Answer draft has a newer revision. Refresh to load the latest draft.",
        )

    practice_mode = get_practice_mode(iv_session)
    if ans.answer_status == "submitted" and practice_mode == "simulated":
        raise ApiError(
            409,
            "answer_already_submitted",
            "Submitted answers cannot be edited in simulated mock interview mode.",
        )

    now = iv_repo.utc_now()
    if ans.first_saved_at is None:
        ans.first_saved_at = now
    ans.answer_text = payload.answer_text
    if ans.answer_status != "submitted":
        ans.answer_status = "draft" if payload.answer_text.strip() else "unanswered"
    _apply_input_provenance(ans, payload.input_mode, payload.input_metadata)
    ans.revision += 1
    if iv_session.status == "ready":
        iv_session.status = "in_progress"
        if iv_session.started_at is None:
            iv_session.started_at = now
        iv_session.resumed_at = now
    iv_session.current_question_id = question_id
    if hasattr(session, "flush"):
        session.flush()
    response = serialize_session_detail(iv_session, questions, answers_by_q)
    session.commit()
    return response


def submit_answer(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    question_id: UUID,
    payload: InterviewAnswerSubmitRequest,
    settings: Settings | None = None,
) -> InterviewSessionDetailResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    _assert_session_mutable(iv_session)

    ans = answers_by_q.get(question_id)
    if ans is None:
        raise ApiError(
            404, "interview_question_not_found", "Question was not found in this session."
        )

    if payload.expected_revision is not None and payload.expected_revision != ans.revision:
        raise ApiError(
            409,
            "answer_revision_conflict",
            "Answer has a newer revision. Refresh to load the latest version.",
        )

    practice_mode = get_practice_mode(iv_session)
    if ans.answer_status == "submitted" and practice_mode == "simulated":
        raise ApiError(
            409,
            "answer_already_submitted",
            "Submitted answers cannot be modified in simulated mock interview mode.",
        )

    trimmed = payload.answer_text.strip()
    if not trimmed:
        raise ApiError(422, "empty_answer", "Answer text cannot be blank when submitting.")

    now = iv_repo.utc_now()
    if ans.first_saved_at is None:
        ans.first_saved_at = now
    ans.answer_text = trimmed
    ans.answer_status = "submitted"
    _apply_input_provenance(ans, payload.input_mode, payload.input_metadata)
    ans.submitted_at = now
    ans.revision += 1

    if iv_session.status == "ready":
        iv_session.status = "in_progress"
        if iv_session.started_at is None:
            iv_session.started_at = now
        iv_session.resumed_at = now
    iv_session.revision += 1
    _recalculate_counts_and_advance(iv_session, questions, answers_by_q)

    decisions = []
    if settings is not None and (iv_session.configuration or {}).get("difficulty") == "adaptive":
        triggering_q = next((q for q in questions if q.id == question_id), None)
        if triggering_q is not None:
            maybe_apply_adaptive_difficulty(
                session,
                user_id=user_id,
                iv_session=iv_session,
                questions=questions,
                answers_by_q=answers_by_q,
                triggering_question=triggering_q,
                triggering_answer=ans,
                settings=settings,
            )
        decisions = iv_repo.list_adaptive_decisions_for_session(session, user_id, session_id)

    if hasattr(session, "flush"):
        session.flush()
    response = serialize_session_detail(iv_session, questions, answers_by_q, decisions)
    session.commit()
    return response


def skip_question(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    question_id: UUID,
) -> InterviewSessionDetailResponse:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    _assert_session_mutable(iv_session)

    ans = answers_by_q.get(question_id)
    if ans is None:
        raise ApiError(
            404, "interview_question_not_found", "Question was not found in this session."
        )

    if ans.answer_status != "submitted":
        ans.answer_status = "skipped"
        ans.revision += 1

    iv_session.revision += 1
    _recalculate_counts_and_advance(iv_session, questions, answers_by_q)
    if hasattr(session, "flush"):
        session.flush()
    response = serialize_session_detail(iv_session, questions, answers_by_q)
    session.commit()
    return response


def request_followup_for_question(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    question_id: UUID,
    payload: InterviewFollowupRequest,
    settings: Settings,
) -> InterviewSessionDetailResponse:
    if not payload.consent_external_ai:
        raise ApiError(
            400,
            "external_ai_consent_required",
            "External AI processing consent is required for adaptive follow-ups.",
        )

    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, questions, answers_by_q = bundle
    _assert_session_mutable(iv_session)

    cfg = iv_session.configuration or {}
    if not cfg.get("adaptive_followups_enabled", True):
        raise ApiError(
            422,
            "followups_disabled",
            "Adaptive follow-ups are disabled for this interview session.",
        )

    max_followups = int(cfg.get("max_followups", 3))
    if iv_session.followup_count >= max_followups:
        raise ApiError(
            422,
            "followup_budget_exhausted",
            f"Maximum follow-up allowance ({max_followups}) has been reached for this session.",
        )

    target_q = next((q for q in questions if q.id == question_id), None)
    if target_q is None:
        raise ApiError(404, "interview_question_not_found", "Question was not found.")
    if target_q.is_followup:
        raise ApiError(
            422,
            "nested_followup_not_allowed",
            "Follow-up questions cannot spawn another follow-up.",
        )

    already_has_followup = any(q.parent_question_id == target_q.id for q in questions)
    if already_has_followup:
        raise ApiError(
            409,
            "followup_already_exists",
            "A follow-up question has already been generated for this primary question.",
        )

    ans = answers_by_q.get(target_q.id)
    if ans is None or ans.answer_status != "submitted" or not ans.answer_text.strip():
        raise ApiError(
            422,
            "submitted_answer_required",
            "Submit a non-empty answer before requesting a follow-up question.",
        )

    previously_asked = [q.question_text for q in questions]
    target_role = iv_session.target_role
    is_adaptive = cfg.get("difficulty") == "adaptive"

    try:
        gen = generate_adaptive_followup(
            target_role=target_role,
            primary_question_text=target_q.question_text,
            primary_category=target_q.category,
            primary_difficulty=target_q.difficulty,
            submitted_answer=ans.answer_text,
            previously_asked=previously_asked,
            is_adaptive_difficulty=is_adaptive,
            settings=settings,
            allow_fallback=payload.allow_fallback,
        )
    except AIProviderError as exc:
        raise map_interview_ai_error(exc) from exc

    # Shift sequence numbers after target_q so follow-up appears immediately after parent
    insert_seq = target_q.sequence_number + 1
    for q in questions:
        if q.sequence_number >= insert_seq:
            q.sequence_number += 1

    new_q, new_ans = iv_repo.add_followup_question(
        session,
        user_id=user_id,
        iv_session=iv_session,
        parent_question_id=target_q.id,
        sequence_number=insert_seq,
        question_text=gen.draft.question_text,
        category=target_q.category,
        difficulty=gen.draft.difficulty,
        topic=gen.draft.topic,
        expected_concepts=gen.draft.expected_concepts,
        evaluation_criteria=gen.draft.evaluation_criteria,
        generation_metadata={
            "question_intent": gen.draft.question_intent,
            "prompt_version": gen.prompt_version,
            "recommended_next_difficulty": gen.draft.recommended_next_difficulty,
            "difficulty_adjustment_reason": gen.draft.difficulty_adjustment_reason,
            "estimated_answer_duration_seconds": 150,
        },
    )

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="interview_followup_generation",
        provider=gen.provider,
        model=gen.model,
        prompt_version=gen.prompt_version,
        request_status="succeeded",
        input_tokens=gen.usage.input_tokens,
        output_tokens=gen.usage.output_tokens,
        latency_ms=gen.usage.latency_ms,
        retry_count=gen.retry_count,
    )

    updated_questions = sorted(
        [*questions, new_q], key=lambda item: (item.sequence_number, item.created_at)
    )
    answers_by_q[new_q.id] = new_ans
    response = serialize_session_detail(iv_session, updated_questions, answers_by_q)
    session.commit()
    return response
