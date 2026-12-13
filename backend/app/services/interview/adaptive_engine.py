from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.exceptions import AIProviderError
from app.ai.prompts.interview_question_generation_v1 import (
    SYSTEM_INSTRUCTIONS,
    build_question_generation_user_prompt,
)
from app.ai.providers.base import StructuredGenerationRequest
from app.ai.schemas.interview import InterviewQuestionBatch
from app.ai.service import AIService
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
from app.services.interview.answer_evaluator import evaluate_answer_batch
from app.services.interview.evaluation_scoring import compute_answer_weighted_score
from app.services.interview.planner import InterviewPlan
from app.services.interview.question_validator import validate_question_batch

ADAPTIVE_POLICY_VERSION = "adaptive_difficulty_v1"
DIFFICULTY_LEVELS = ("beginner", "intermediate", "advanced")
LOW_THRESHOLD = 40.0
HIGH_THRESHOLD = 80.0
MIN_ASSESSMENTS = 2
COOLDOWN_ANSWERS = 2


@dataclass(frozen=True)
class PolicyDecision:
    previous_difficulty: str
    new_difficulty: str
    reason_code: str
    recent_average_score: float | None
    changed: bool


def evaluate_adaptive_policy(
    *,
    current_difficulty: str,
    recent_scores: list[float],
    answers_since_last_change: int,
) -> PolicyDecision:
    curr = current_difficulty if current_difficulty in DIFFICULTY_LEVELS else "intermediate"
    if len(recent_scores) < MIN_ASSESSMENTS:
        return PolicyDecision(
            previous_difficulty=curr,
            new_difficulty=curr,
            reason_code="insufficient_assessments",
            recent_average_score=round(sum(recent_scores) / len(recent_scores), 2)
            if recent_scores
            else None,
            changed=False,
        )

    if answers_since_last_change < COOLDOWN_ANSWERS:
        avg = round(sum(recent_scores[-MIN_ASSESSMENTS:]) / MIN_ASSESSMENTS, 2)
        return PolicyDecision(
            previous_difficulty=curr,
            new_difficulty=curr,
            reason_code="cooldown_active",
            recent_average_score=avg,
            changed=False,
        )

    window = recent_scores[-MIN_ASSESSMENTS:]
    avg = round(sum(window) / len(window), 2)
    idx = DIFFICULTY_LEVELS.index(curr)

    if avg < LOW_THRESHOLD:
        if idx == 0:
            return PolicyDecision(curr, curr, "clamped_at_beginner", avg, False)
        return PolicyDecision(
            curr, DIFFICULTY_LEVELS[idx - 1], "score_below_40_decrease", avg, True
        )

    if avg >= HIGH_THRESHOLD:
        if idx == len(DIFFICULTY_LEVELS) - 1:
            return PolicyDecision(curr, curr, "clamped_at_advanced", avg, False)
        return PolicyDecision(
            curr, DIFFICULTY_LEVELS[idx + 1], "score_at_least_80_increase", avg, True
        )

    return PolicyDecision(curr, curr, "score_40_to_80_maintain", avg, False)


def _ensure_formative_assessment(
    session: Session,
    *,
    user_id: UUID,
    iv_session: InterviewSession,
    question: InterviewQuestion,
    answer: InterviewAnswer,
    settings: Settings,
) -> dict | None:
    meta = dict(answer.input_metadata or {})
    cached = meta.get("formative_assessment")
    if isinstance(cached, dict) and cached.get("weighted_score") is not None:
        return cached

    item = {
        "question_id": question.id,
        "sequence_number": question.sequence_number,
        "question_text": question.question_text,
        "category": question.category,
        "difficulty": question.difficulty,
        "topic": question.topic,
        "is_followup": question.is_followup,
        "parent_question_id": question.parent_question_id,
        "expected_concepts": list(question.expected_concepts or []),
        "evaluation_criteria": list(question.evaluation_criteria or []),
        "answer_id": answer.id,
        "answer_status": answer.answer_status,
        "answer_text": answer.answer_text,
    }
    try:
        batch = evaluate_answer_batch(
            items=[item],
            context_snapshot=dict(iv_session.context_snapshot or {}),
            target_role=iv_session.target_role,
            settings=settings,
            allow_fallback=False,
        )
    except (AIProviderError, ApiError):
        return None

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="interview_formative_assessment",
        provider=batch.provider,
        model=batch.model,
        prompt_version=batch.prompt_version,
        request_status="succeeded",
        input_tokens=batch.usage.input_tokens if batch.usage else None,
        output_tokens=batch.usage.output_tokens if batch.usage else None,
        latency_ms=batch.usage.latency_ms if batch.usage else 0,
        retry_count=batch.retry_count,
        error_category=None,
    )

    draft = batch.drafts_by_qid.get(str(question.id))
    if draft is None:
        return None

    weighted_score, _ = compute_answer_weighted_score(
        category=question.category,
        criterion_assessments=[c.model_dump() for c in draft.criterion_assessments],
    )
    assessment = {
        "question_id": str(question.id),
        "answer_id": str(answer.id),
        "weighted_score": weighted_score,
        "provider": batch.provider,
        "model": batch.model,
        "policy_version": ADAPTIVE_POLICY_VERSION,
    }
    meta["formative_assessment"] = assessment
    answer.input_metadata = meta
    if hasattr(session, "flush"):
        session.flush()
    return assessment


def _generate_single_replacement_question(
    session: Session,
    *,
    user_id: UUID,
    iv_session: InterviewSession,
    target_question: InterviewQuestion,
    new_difficulty: str,
    existing_texts: set[str],
    settings: Settings,
) -> bool:
    cfg = dict(iv_session.configuration or {})
    snap = dict(iv_session.context_snapshot or {})
    plan = InterviewPlan(
        context_type=iv_session.context_type,  # type: ignore[arg-type]
        interview_type=cfg.get("interview_type", "mixed"),
        requested_difficulty="adaptive",
        starting_difficulty=new_difficulty,
        primary_question_count=1,
        estimated_duration_minutes=3,
        category_allocation={target_question.category: 1},  # type: ignore[dict-item]
        focus_topics=list(snap.get("focus_topics") or []),
        gap_topics=list(snap.get("gap_topics") or []),
        has_projects=bool((snap.get("candidate_profile") or {}).get("projects")),
        has_candidate_profile=bool(snap.get("candidate_profile")),
    )
    user_prompt = build_question_generation_user_prompt(
        plan=plan.to_dict(),
        context_snapshot_sanitized=snap,
    )
    avoid_note = (
        f"\n\nGenerate exactly 1 '{target_question.category}' question at '{new_difficulty}' "
        "difficulty. Do NOT repeat any of these existing questions:\n- "
        + "\n- ".join(sorted(existing_texts)[:15])
    )
    req = StructuredGenerationRequest(
        schema_name="interview_adaptive_replacement_v1",
        system_instructions=SYSTEM_INSTRUCTIONS,
        user_prompt=user_prompt + avoid_note,
        response_schema=InterviewQuestionBatch,
        temperature=0.3,
        max_output_tokens=1500,
    )
    try:
        res = AIService(settings).generate_structured(req, allow_fallback=False)
    except (AIProviderError, ApiError):
        return False

    cp_repo.record_ai_usage_log(
        session,
        user_id=user_id,
        operation_type="interview_adaptive_replacement",
        provider=res.usage.provider,
        model=res.usage.model,
        prompt_version="interview_question_generation_v1",
        request_status="succeeded",
        input_tokens=res.usage.input_tokens,
        output_tokens=res.usage.output_tokens,
        latency_ms=res.usage.latency_ms,
        retry_count=res.retry_count,
        error_category=None,
    )

    validated, _val_warnings, errors = validate_question_batch(
        batch=res.parsed,
        expected_count=1,
        context_snapshot=snap,
    )
    if not validated or errors:
        return False

    draft = validated[0]
    if draft.question_text.strip().lower() in {t.strip().lower() for t in existing_texts}:
        return False

    target_question.question_text = draft.question_text.strip()
    target_question.difficulty = new_difficulty
    target_question.topic = draft.topic.strip()
    target_question.source_references = {
        "source_type": draft.source_type,
        "candidate_evidence_references": [
            r.model_dump() for r in draft.candidate_evidence_references
        ],
        "job_requirement_references": list(draft.job_requirement_references),
    }
    target_question.expected_concepts = list(draft.expected_concepts)
    target_question.evaluation_criteria = list(draft.evaluation_criteria)
    meta = dict(target_question.generation_metadata or {})
    meta["adapted_from_difficulty"] = meta.get("difficulty", target_question.difficulty)
    meta["adapted_to_difficulty"] = new_difficulty
    meta["adaptive_policy_version"] = ADAPTIVE_POLICY_VERSION
    target_question.generation_metadata = meta
    if hasattr(session, "flush"):
        session.flush()
    return True


def maybe_apply_adaptive_difficulty(
    session: Session,
    *,
    user_id: UUID,
    iv_session: InterviewSession,
    questions: list[InterviewQuestion],
    answers_by_q: dict[UUID, InterviewAnswer],
    triggering_question: InterviewQuestion,
    triggering_answer: InterviewAnswer,
    settings: Settings,
) -> InterviewAdaptiveDecision | None:
    cfg = dict(iv_session.configuration or {})
    if cfg.get("difficulty") != "adaptive":
        return None
    if triggering_question.is_followup or triggering_answer.answer_status != "submitted":
        return None

    existing_decision = iv_repo.get_adaptive_decision_by_trigger(
        session, user_id, iv_session.id, triggering_answer.id
    )
    if existing_decision is not None:
        return existing_decision

    current_difficulty = str(cfg.get("current_difficulty") or "intermediate")
    assessment = _ensure_formative_assessment(
        session,
        user_id=user_id,
        iv_session=iv_session,
        question=triggering_question,
        answer=triggering_answer,
        settings=settings,
    )

    if assessment is None:
        decision = InterviewAdaptiveDecision(
            user_id=user_id,
            session_id=iv_session.id,
            triggering_answer_id=triggering_answer.id,
            policy_version=ADAPTIVE_POLICY_VERSION,
            recent_assessment_refs=[],
            recent_average_score=None,
            previous_difficulty=current_difficulty,
            new_difficulty=current_difficulty,
            reason_code="provider_unavailable_maintain",
            affected_question_id=None,
            application_status="maintained",
        )
        session.add(decision)
        warnings = list(iv_session.warnings or [])
        note = "Adaptive assessment temporarily unavailable; continuing at current difficulty."
        if note not in warnings:
            warnings.append(note)
            iv_session.warnings = warnings
        if hasattr(session, "flush"):
            session.flush()
        return decision

    # Collect valid primary formative assessments in sequence order
    recent_refs: list[dict] = []
    submitted_primary_count = 0
    for q in sorted(questions, key=lambda x: x.sequence_number):
        if q.is_followup:
            continue
        a = answers_by_q.get(q.id)
        if a is None or a.answer_status != "submitted":
            continue
        submitted_primary_count += 1
        fa = (a.input_metadata or {}).get("formative_assessment")
        if isinstance(fa, dict) and fa.get("weighted_score") is not None:
            recent_refs.append(fa)

    prior_decisions = iv_repo.list_adaptive_decisions_for_session(session, user_id, iv_session.id)
    has_applied = any(d.application_status == "applied" for d in prior_decisions)
    last_change_count = int(cfg.get("last_adaptive_change_answer_count", 0))
    answers_since_change = (
        submitted_primary_count
        if not has_applied
        else max(0, submitted_primary_count - last_change_count)
    )

    policy = evaluate_adaptive_policy(
        current_difficulty=current_difficulty,
        recent_scores=[float(r["weighted_score"]) for r in recent_refs],
        answers_since_last_change=answers_since_change,
    )

    affected_q_id: UUID | None = None
    app_status = "maintained"

    if policy.changed:
        next_unattempted = next(
            (
                q
                for q in sorted(questions, key=lambda x: x.sequence_number)
                if not q.is_followup
                and q.sequence_number > triggering_question.sequence_number
                and (
                    answers_by_q.get(q.id) is None
                    or answers_by_q[q.id].answer_status == "unanswered"
                )
            ),
            None,
        )
        if next_unattempted is not None:
            existing_texts = {q.question_text for q in questions}
            replaced = _generate_single_replacement_question(
                session,
                user_id=user_id,
                iv_session=iv_session,
                target_question=next_unattempted,
                new_difficulty=policy.new_difficulty,
                existing_texts=existing_texts,
                settings=settings,
            )
            if replaced:
                affected_q_id = next_unattempted.id
                app_status = "applied"
                cfg["current_difficulty"] = policy.new_difficulty
                cfg["last_adaptive_change_answer_count"] = submitted_primary_count
                iv_session.configuration = cfg
            else:
                app_status = "fallback_kept_original"
        else:
            app_status = "no_remaining_primary_questions"

    decision = InterviewAdaptiveDecision(
        user_id=user_id,
        session_id=iv_session.id,
        triggering_answer_id=triggering_answer.id,
        policy_version=ADAPTIVE_POLICY_VERSION,
        recent_assessment_refs=recent_refs[-MIN_ASSESSMENTS:],
        recent_average_score=policy.recent_average_score,
        previous_difficulty=policy.previous_difficulty,
        new_difficulty=policy.new_difficulty
        if app_status == "applied"
        else policy.previous_difficulty,
        reason_code=policy.reason_code,
        affected_question_id=affected_q_id,
        application_status=app_status,
    )
    session.add(decision)
    if hasattr(session, "flush"):
        session.flush()
    return decision
