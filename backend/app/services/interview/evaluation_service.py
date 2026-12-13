import hashlib
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.prompts.interview_answer_evaluation_v1 import PROMPT_VERSION as EVAL_PROMPT_VERSION
from app.ai.schemas.evaluation import RUBRIC_VERSION, SCORING_METHODOLOGY_VERSION
from app.core.errors import ApiError
from app.core.settings import Settings
from app.models.evaluation import AnswerEvaluation, InterviewEvaluationRun, PerformanceReport
from app.models.interview import InterviewSession
from app.repositories import candidate_profiles as cp_repo
from app.repositories import evaluations as eval_repo
from app.repositories import interviews as iv_repo
from app.schemas.evaluation import (
    AnswerEvaluationResponse,
    CategoryScoreSummary,
    ConceptAssessmentItem,
    CriterionScoreItem,
    EvaluationCreateRequest,
    EvaluationRetryRequest,
    EvaluationRunResponse,
    PerformanceOverviewResponse,
    PerformanceReportListResponse,
    PerformanceReportResponse,
    PerformanceReportSummaryItem,
    PreparationPlanItem,
)
from app.services.interview.answer_evaluator import evaluate_answer_batch
from app.services.interview.evaluation_scoring import compute_report_metrics
from app.services.interview.report_builder import build_deterministic_report_synthesis
from app.services.interview.session_service import get_evaluation_input_bundle

EVAL_BATCH_SIZE = 4


def _active_provider_and_model(settings: Settings) -> tuple[str, str]:
    provider = settings.ai_provider
    model = settings.groq_model if provider == "groq" else settings.gemini_model
    return provider, model


def _compute_eval_fingerprint(
    *,
    session_id: UUID,
    submitted_items: list[dict],
    provider: str,
    model: str,
) -> str:
    payload = {
        "session_id": str(session_id),
        "rubric_version": RUBRIC_VERSION,
        "scoring_methodology": SCORING_METHODOLOGY_VERSION,
        "prompt_version": EVAL_PROMPT_VERSION,
        "provider": provider,
        "model": model,
        "answers": [
            {"q": str(it["question_id"]), "a": it["answer_text"]} for it in submitted_items
        ],
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _serialize_answer_evals(
    session_items: list[dict],
    evals_by_qid: dict[str, AnswerEvaluation],
    run_id: UUID,
    session_id: UUID,
) -> list[AnswerEvaluationResponse]:
    out: list[AnswerEvaluationResponse] = []
    for item in session_items:
        qid = str(item["question_id"])
        ev = evals_by_qid.get(qid)
        if ev is None:
            out.append(
                AnswerEvaluationResponse(
                    id=item["question_id"],
                    evaluation_run_id=run_id,
                    session_id=session_id,
                    question_id=item["question_id"],
                    sequence_number=item["sequence_number"],
                    question_text=item["question_text"],
                    category=item["category"],
                    difficulty=item["difficulty"],
                    is_followup=item["is_followup"],
                    answer_status=item["answer_status"],
                    submitted_answer=item["answer_text"],
                    rubric_id="not_applicable",
                    rubric_version=RUBRIC_VERSION,
                    feedback=(
                        "Question was skipped; not evaluated for answer quality."
                        if item["answer_status"] == "skipped"
                        else "Evaluation unavailable."
                    ),
                    suggested_answer="",
                    weighted_score=None,
                    status="skipped" if item["answer_status"] == "skipped" else "unavailable",
                )
            )
        else:
            out.append(
                AnswerEvaluationResponse(
                    id=ev.id,
                    evaluation_run_id=ev.evaluation_run_id,
                    session_id=ev.session_id,
                    question_id=ev.question_id,
                    sequence_number=item["sequence_number"],
                    question_text=item["question_text"],
                    category=item["category"],
                    difficulty=item["difficulty"],
                    is_followup=item["is_followup"],
                    answer_status=item["answer_status"],
                    submitted_answer=item["answer_text"],
                    rubric_id=ev.rubric_id,
                    rubric_version=ev.rubric_version,
                    criterion_assessments=[
                        CriterionScoreItem.model_validate(c)
                        for c in (ev.criterion_assessments or [])
                    ],
                    concept_assessments=[
                        ConceptAssessmentItem.model_validate(c)
                        for c in (ev.concept_assessments or [])
                    ],
                    evidence_references=list(ev.evidence_references or []),
                    strengths=list(ev.strengths or []),
                    improvement_areas=list(ev.improvement_areas or []),
                    feedback=ev.feedback,
                    suggested_answer=ev.suggested_answer,
                    study_topics=list(ev.study_topics or []),
                    assessment_limitations=list(ev.assessment_limitations or []),
                    weighted_score=ev.weighted_score,
                    status=ev.status,
                    error_message=ev.error_message,
                )
            )
    return out


def _serialize_report(
    *,
    report: PerformanceReport,
    iv_session: InterviewSession,
    session_items: list[dict],
    evals_by_qid: dict[str, AnswerEvaluation],
) -> PerformanceReportResponse:
    cfg = iv_session.configuration or {}
    return PerformanceReportResponse(
        id=report.id,
        session_id=report.session_id,
        evaluation_run_id=report.evaluation_run_id,
        target_role=iv_session.target_role,
        company=iv_session.company,
        context_type=iv_session.context_type,
        interview_type=cfg.get("interview_type", "mixed"),
        difficulty=cfg.get("difficulty", "intermediate"),
        report_version=report.report_version,
        scoring_methodology_version=report.scoring_methodology_version,
        primary_answer_quality=report.primary_answer_quality,
        primary_answer_coverage=report.primary_answer_coverage,
        primary_coverage_adjusted_score=report.primary_coverage_adjusted_score,
        followup_answer_quality=report.followup_answer_quality,
        category_scores=[
            CategoryScoreSummary.model_validate(c) for c in (report.category_scores or [])
        ],
        completion_statistics=dict(report.completion_statistics or {}),
        evaluation_coverage=dict(report.evaluation_coverage or {}),
        strengths=list(report.strengths or []),
        improvement_areas=list(report.improvement_areas or []),
        preparation_plan=[
            PreparationPlanItem.model_validate(p) for p in (report.preparation_plan or [])
        ],
        assessment_limitations=list(report.assessment_limitations or []),
        answers=_serialize_answer_evals(
            session_items, evals_by_qid, report.evaluation_run_id, report.session_id
        ),
        created_at=report.created_at,
    )


def _serialize_run(
    *,
    run: InterviewEvaluationRun,
    report: PerformanceReport | None,
    iv_session: InterviewSession,
    session_items: list[dict],
    evals_by_qid: dict[str, AnswerEvaluation],
) -> EvaluationRunResponse:
    return EvaluationRunResponse(
        id=run.id,
        session_id=run.session_id,
        evaluation_version=run.evaluation_version,
        rubric_version=run.rubric_version,
        scoring_methodology_version=run.scoring_methodology_version,
        prompt_version=run.prompt_version,
        provider=run.provider,
        model=run.model,
        status=run.status,
        total_eligible_answers=run.total_eligible_answers,
        evaluated_answer_count=run.evaluated_answer_count,
        failed_answer_count=run.failed_answer_count,
        revision=run.revision,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
        updated_at=run.updated_at,
        report=(
            _serialize_report(
                report=report,
                iv_session=iv_session,
                session_items=session_items,
                evals_by_qid=evals_by_qid,
            )
            if report is not None
            else None
        ),
    )


def _execute_batches_and_finalize(
    session: Session,
    *,
    user_id: UUID,
    run: InterviewEvaluationRun,
    iv_session: InterviewSession,
    session_items: list[dict],
    target_items: list[dict],
    existing_evals: dict[str, AnswerEvaluation],
    settings: Settings,
    allow_fallback: bool,
) -> tuple[PerformanceReport, dict[str, AnswerEvaluation]]:
    cfg = iv_session.configuration or {}
    difficulty = str(cfg.get("difficulty", "intermediate"))
    evals_by_qid = dict(existing_evals)

    batch_size = 1 if settings.ai_provider == "gemini" else EVAL_BATCH_SIZE
    for start in range(0, len(target_items), batch_size):
        chunk = target_items[start : start + batch_size]
        batch_out = evaluate_answer_batch(
            target_role=iv_session.target_role,
            difficulty=difficulty,
            batch_items=chunk,
            settings=settings,
            allow_fallback=allow_fallback,
        )

        # Record redacted usage log
        had_success = any(r.validated is not None for r in batch_out.results)
        cp_repo.record_ai_usage_log(
            session,
            user_id=user_id,
            operation_type="interview_answer_evaluation",
            provider=batch_out.provider,
            model=batch_out.model,
            prompt_version=batch_out.prompt_version,
            request_status="succeeded" if had_success else "failed",
            input_tokens=batch_out.usage.input_tokens if batch_out.usage else None,
            output_tokens=batch_out.usage.output_tokens if batch_out.usage else None,
            latency_ms=batch_out.usage.latency_ms if batch_out.usage else 0,
            retry_count=batch_out.retry_count,
            error_category=None if had_success else "evaluation_batch_failed",
        )

        item_lookup = {str(it["question_id"]): it for it in chunk}
        for res in batch_out.results:
            src_item = item_lookup[res.question_id]
            if res.validated is not None and res.computed_score is not None:
                payload = {
                    "rubric_id": res.validated.rubric_id,
                    "rubric_version": res.validated.rubric_version,
                    "criterion_assessments": [
                        {
                            "criterion_id": c.criterion_id,
                            "label": c.label,
                            "rating": c.rating,
                            "original_weight": c.original_weight,
                            "effective_weight": c.effective_weight,
                            "applicable": c.applicable,
                            "explanation": c.explanation,
                            "evidence_references": c.evidence_references,
                        }
                        for c in res.computed_score.criteria
                    ],
                    "concept_assessments": [
                        c.model_dump(mode="json") for c in res.validated.concepts
                    ],
                    "evidence_references": res.validated.evidence_references,
                    "strengths": res.validated.strengths,
                    "improvement_areas": res.validated.improvement_areas,
                    "feedback": res.validated.concise_feedback,
                    "suggested_answer": res.validated.suggested_answer,
                    "study_topics": res.validated.study_topics,
                    "assessment_limitations": res.validated.assessment_limitations,
                    "weighted_score": res.computed_score.weighted_score,
                    "status": "completed",
                    "error_message": None,
                }
            else:
                payload = {
                    "rubric_id": f"{src_item['category']}_v1",
                    "rubric_version": RUBRIC_VERSION,
                    "criterion_assessments": [],
                    "concept_assessments": [],
                    "evidence_references": [],
                    "strengths": [],
                    "improvement_areas": [],
                    "feedback": "Answer evaluation failed and can be retried.",
                    "suggested_answer": "",
                    "study_topics": [],
                    "assessment_limitations": ["Automated evaluation failed for this answer."],
                    "weighted_score": None,
                    "status": "failed",
                    "error_message": res.error_message or "Evaluation failed.",
                }

            saved = eval_repo.upsert_answer_evaluation(
                session,
                user_id=user_id,
                evaluation_run_id=run.id,
                session_id=iv_session.id,
                question_id=src_item["question_id"],
                answer_id=None,
                payload=payload,
            )
            evals_by_qid[res.question_id] = saved

    eval_dicts = {
        qid: {
            "status": ev.status,
            "weighted_score": ev.weighted_score,
            "strengths": ev.strengths,
            "improvement_areas": ev.improvement_areas,
            "concept_assessments": ev.concept_assessments,
            "study_topics": ev.study_topics,
            "assessment_limitations": ev.assessment_limitations,
        }
        for qid, ev in evals_by_qid.items()
    }
    metrics = compute_report_metrics(
        session_items=session_items,
        evaluations_by_qid=eval_dicts,
    )
    synthesis = build_deterministic_report_synthesis(
        session_items=session_items,
        evaluations_by_qid=eval_dicts,
        metrics=metrics,
    )

    eval_count = sum(1 for ev in evals_by_qid.values() if ev.status == "completed")
    fail_count = sum(1 for ev in evals_by_qid.values() if ev.status == "failed")
    run.evaluated_answer_count = eval_count
    run.failed_answer_count = fail_count
    if run.total_eligible_answers == 0 or fail_count == 0:
        run.status = "completed"
    elif eval_count > 0:
        run.status = "partially_completed"
    else:
        run.status = "failed"
    run.completed_at = datetime.now(UTC)
    run.revision += 1

    report = eval_repo.upsert_performance_report(
        session,
        user_id=user_id,
        session_id=iv_session.id,
        evaluation_run_id=run.id,
        report_version=run.evaluation_version,
        scoring_methodology_version=SCORING_METHODOLOGY_VERSION,
        metrics=metrics,
        synthesis=synthesis,
    )
    return report, evals_by_qid


def start_or_get_evaluation(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    payload: EvaluationCreateRequest,
    settings: Settings,
) -> EvaluationRunResponse:
    if not payload.consent_external_ai:
        raise ApiError(
            400,
            "external_ai_consent_required",
            "Explicit consent is required before sending submitted answers for AI evaluation.",
        )

    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, _questions, _answers = bundle
    if iv_session.status != "completed":
        raise ApiError(
            422,
            "interview_not_completed",
            "Only completed interview sessions can be evaluated.",
        )

    eval_bundle = get_evaluation_input_bundle(session, user_id=user_id, session_id=session_id)
    session_items = eval_bundle["items"]
    submitted_items = [
        it
        for it in session_items
        if it["answer_status"] == "submitted" and str(it["answer_text"]).strip()
    ]

    provider, model = _active_provider_and_model(settings)
    fingerprint = _compute_eval_fingerprint(
        session_id=session_id,
        submitted_items=submitted_items,
        provider=provider,
        model=model,
    )

    if not payload.force_reevaluation:
        existing_run = eval_repo.get_run_by_fingerprint(session, user_id, session_id, fingerprint)
        if existing_run is not None:
            existing_evals = {
                str(ev.question_id): ev
                for ev in eval_repo.list_answer_evaluations_for_run(
                    session, user_id, existing_run.id
                )
            }
            existing_report = eval_repo.get_report_by_run(session, user_id, existing_run.id)
            return _serialize_run(
                run=existing_run,
                report=existing_report,
                iv_session=iv_session,
                session_items=session_items,
                evals_by_qid=existing_evals,
            )

    eval_version = eval_repo.next_evaluation_version(session, user_id, session_id)
    run = eval_repo.create_evaluation_run(
        session,
        user_id=user_id,
        session_id=session_id,
        evaluation_version=eval_version,
        source_fingerprint=fingerprint,
        rubric_version=RUBRIC_VERSION,
        scoring_methodology_version=SCORING_METHODOLOGY_VERSION,
        prompt_version=EVAL_PROMPT_VERSION,
        provider=provider,
        model=model,
        status="evaluating",
        total_eligible_answers=len(submitted_items),
        started_at=datetime.now(UTC),
    )

    report, evals_by_qid = _execute_batches_and_finalize(
        session,
        user_id=user_id,
        run=run,
        iv_session=iv_session,
        session_items=session_items,
        target_items=submitted_items,
        existing_evals={},
        settings=settings,
        allow_fallback=payload.allow_fallback,
    )

    response = _serialize_run(
        run=run,
        report=report,
        iv_session=iv_session,
        session_items=session_items,
        evals_by_qid=evals_by_qid,
    )
    session.commit()
    return response


def get_latest_evaluation_for_session(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> EvaluationRunResponse | None:
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, _questions, _answers = bundle
    run = eval_repo.get_latest_run_for_session(session, user_id, session_id)
    if run is None:
        return None
    eval_bundle = get_evaluation_input_bundle(session, user_id=user_id, session_id=session_id)
    evals_by_qid = {
        str(ev.question_id): ev
        for ev in eval_repo.list_answer_evaluations_for_run(session, user_id, run.id)
    }
    report = eval_repo.get_report_by_run(session, user_id, run.id)
    return _serialize_run(
        run=run,
        report=report,
        iv_session=iv_session,
        session_items=eval_bundle["items"],
        evals_by_qid=evals_by_qid,
    )


def get_evaluation_run_detail(
    session: Session,
    *,
    user_id: UUID,
    evaluation_id: UUID,
) -> EvaluationRunResponse:
    run = eval_repo.get_run_for_user(session, user_id, evaluation_id)
    if run is None:
        raise ApiError(404, "evaluation_not_found", "Interview evaluation run was not found.")
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, run.session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, _q, _a = bundle
    eval_bundle = get_evaluation_input_bundle(session, user_id=user_id, session_id=run.session_id)
    evals_by_qid = {
        str(ev.question_id): ev
        for ev in eval_repo.list_answer_evaluations_for_run(session, user_id, run.id)
    }
    report = eval_repo.get_report_by_run(session, user_id, run.id)
    return _serialize_run(
        run=run,
        report=report,
        iv_session=iv_session,
        session_items=eval_bundle["items"],
        evals_by_qid=evals_by_qid,
    )


def retry_evaluation_run(
    session: Session,
    *,
    user_id: UUID,
    evaluation_id: UUID,
    payload: EvaluationRetryRequest,
    settings: Settings,
) -> EvaluationRunResponse:
    if not payload.consent_external_ai:
        raise ApiError(
            400,
            "external_ai_consent_required",
            "Explicit consent is required to retry failed answer evaluations.",
        )
    run = eval_repo.get_run_for_user(session, user_id, evaluation_id)
    if run is None:
        raise ApiError(404, "evaluation_not_found", "Interview evaluation run was not found.")
    bundle = iv_repo.get_session_bundle_for_user(session, user_id, run.session_id)
    if bundle is None:
        raise ApiError(404, "interview_session_not_found", "Interview session was not found.")
    iv_session, _q, _a = bundle

    eval_bundle = get_evaluation_input_bundle(session, user_id=user_id, session_id=run.session_id)
    session_items = eval_bundle["items"]
    existing_evals = {
        str(ev.question_id): ev
        for ev in eval_repo.list_answer_evaluations_for_run(session, user_id, run.id)
    }
    pending_or_failed = [
        it
        for it in session_items
        if it["answer_status"] == "submitted"
        and str(it["answer_text"]).strip()
        and (
            str(it["question_id"]) not in existing_evals
            or existing_evals[str(it["question_id"])].status != "completed"
        )
    ]

    if not pending_or_failed:
        report = eval_repo.get_report_by_run(session, user_id, run.id)
        return _serialize_run(
            run=run,
            report=report,
            iv_session=iv_session,
            session_items=session_items,
            evals_by_qid=existing_evals,
        )

    provider, model = _active_provider_and_model(settings)
    run.provider = provider
    run.model = model
    report, updated_evals = _execute_batches_and_finalize(
        session,
        user_id=user_id,
        run=run,
        iv_session=iv_session,
        session_items=session_items,
        target_items=pending_or_failed,
        existing_evals=existing_evals,
        settings=settings,
        allow_fallback=payload.allow_fallback,
    )
    response = _serialize_run(
        run=run,
        report=report,
        iv_session=iv_session,
        session_items=session_items,
        evals_by_qid=updated_evals,
    )
    session.commit()
    return response


def list_performance_reports(
    session: Session,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
    role_filter: str | None = None,
    interview_type: str | None = None,
    difficulty: str | None = None,
) -> PerformanceReportListResponse:
    rows, total = eval_repo.list_reports_for_user(
        session,
        user_id,
        limit=limit,
        offset=offset,
        role_filter=role_filter,
        interview_type=interview_type,
        difficulty=difficulty,
    )
    items = [
        PerformanceReportSummaryItem(
            id=r.id,
            session_id=r.session_id,
            evaluation_run_id=r.evaluation_run_id,
            target_role=s.target_role,
            company=s.company,
            interview_type=(s.configuration or {}).get("interview_type", "mixed"),
            difficulty=(s.configuration or {}).get("difficulty", "intermediate"),
            report_version=r.report_version,
            primary_answer_quality=r.primary_answer_quality,
            primary_answer_coverage=r.primary_answer_coverage,
            primary_coverage_adjusted_score=r.primary_coverage_adjusted_score,
            followup_answer_quality=r.followup_answer_quality,
            evaluation_status=er.status,
            created_at=r.created_at,
        )
        for r, s, er in rows
    ]
    return PerformanceReportListResponse(items=items, total=total, limit=limit, offset=offset)


def get_performance_report_by_id(
    session: Session,
    *,
    user_id: UUID,
    report_id: UUID,
) -> PerformanceReportResponse:
    found = eval_repo.get_report_by_id_for_user(session, user_id, report_id)
    if found is None:
        raise ApiError(404, "performance_report_not_found", "Performance report was not found.")
    report, iv_session, _run = found
    eval_bundle = get_evaluation_input_bundle(
        session, user_id=user_id, session_id=report.session_id
    )
    evals_by_qid = {
        str(ev.question_id): ev
        for ev in eval_repo.list_answer_evaluations_for_run(
            session, user_id, report.evaluation_run_id
        )
    }
    return _serialize_report(
        report=report,
        iv_session=iv_session,
        session_items=eval_bundle["items"],
        evals_by_qid=evals_by_qid,
    )


def get_performance_overview(
    session: Session,
    *,
    user_id: UUID,
) -> PerformanceOverviewResponse:
    from sqlalchemy import func, select

    raw_completed = (
        session.scalar(
            select(func.count(InterviewSession.id)).where(
                InterviewSession.user_id == user_id,
                InterviewSession.status == "completed",
            )
        )
        if hasattr(session, "scalar")
        else None
    )
    completed_interviews_count = (
        int(raw_completed) if isinstance(raw_completed, (int, float)) else 0
    )

    rows, _total = eval_repo.list_reports_for_user(session, user_id, limit=50, offset=0)
    if not rows:
        return PerformanceOverviewResponse(
            evaluated_interviews_count=0,
            completed_interviews_count=completed_interviews_count,
            awaiting_evaluation_count=completed_interviews_count,
        )

    successful_rows = [
        (r, s, er)
        for r, s, er in rows
        if er.status in ("completed", "partial", "partially_completed")
        and er.evaluated_answer_count > 0
    ]
    successfully_evaluated_count = sum(
        1 for _r, _s, er in successful_rows if er.status == "completed"
    )
    partially_evaluated_count = sum(
        1 for _r, _s, er in successful_rows if er.status in ("partial", "partially_completed")
    )
    failed_evaluations_count = sum(
        1
        for _r, _s, er in rows
        if er.status == "failed"
        or (er.total_eligible_answers > 0 and er.evaluated_answer_count == 0)
    )
    evaluated_session_ids = {r.session_id for r, _s, _er in successful_rows}
    awaiting_evaluation_count = max(0, completed_interviews_count - len(evaluated_session_ids))

    qualities = [
        r.primary_answer_quality
        for r, _s, _er in successful_rows
        if r.primary_answer_quality is not None
    ]
    coverages = [r.primary_answer_coverage for r, _s, _er in rows]

    cat_totals: dict[str, list[float]] = defaultdict(list)
    topic_counts: Counter[str] = Counter()
    summaries: list[PerformanceReportSummaryItem] = []

    for r, s, er in successful_rows:
        summaries.append(
            PerformanceReportSummaryItem(
                id=r.id,
                session_id=r.session_id,
                evaluation_run_id=r.evaluation_run_id,
                target_role=s.target_role,
                company=s.company,
                interview_type=(s.configuration or {}).get("interview_type", "mixed"),
                difficulty=(s.configuration or {}).get("difficulty", "intermediate"),
                report_version=r.report_version,
                primary_answer_quality=r.primary_answer_quality,
                primary_answer_coverage=r.primary_answer_coverage,
                primary_coverage_adjusted_score=r.primary_coverage_adjusted_score,
                followup_answer_quality=r.followup_answer_quality,
                evaluation_status=er.status,
                created_at=r.created_at,
            )
        )
        for cat in r.category_scores or []:
            if cat.get("mean_score") is not None:
                cat_totals[str(cat["category"])].append(float(cat["mean_score"]))
        for prep in r.preparation_plan or []:
            topic = str(prep.get("topic", "")).strip()
            if topic:
                topic_counts[topic] += 1

    category_averages = [
        {
            "category": cat,
            "mean_score": round(sum(scores) / len(scores), 2),
            "sample_count": len(scores),
        }
        for cat, scores in sorted(cat_totals.items())
    ]
    top_study_topics = [
        {"topic": topic, "occurrences": count} for topic, count in topic_counts.most_common(8)
    ]

    return PerformanceOverviewResponse(
        evaluated_interviews_count=len(successful_rows),
        completed_interviews_count=completed_interviews_count,
        successfully_evaluated_count=successfully_evaluated_count,
        partially_evaluated_count=partially_evaluated_count,
        failed_evaluations_count=failed_evaluations_count,
        awaiting_evaluation_count=awaiting_evaluation_count,
        average_primary_answer_quality=round(sum(qualities) / len(qualities), 2)
        if qualities
        else None,
        average_primary_answer_coverage=round(sum(coverages) / len(coverages), 2)
        if coverages
        else None,
        latest_report=summaries[0] if summaries else None,
        category_averages=category_averages,
        top_study_topics=top_study_topics,
        chronological_points=list(reversed(summaries)),
    )
