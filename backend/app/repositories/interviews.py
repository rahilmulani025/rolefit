from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.interview import (
    InterviewAdaptiveDecision,
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
)


def create_interview_session_with_questions(
    session: Session,
    *,
    user_id: UUID,
    candidate_profile_id: UUID | None,
    analysis_id: UUID | None,
    resume_version_id: UUID | None,
    context_type: str,
    context_snapshot: dict,
    source_fingerprint: str,
    target_role: str,
    company: str | None,
    configuration: dict,
    primary_question_count: int,
    provider: str | None,
    model: str | None,
    prompt_version: str | None,
    warnings: list[str],
    questions_payloads: list[dict],
) -> tuple[InterviewSession, list[InterviewQuestion], list[InterviewAnswer]]:
    iv_session = InterviewSession(
        user_id=user_id,
        candidate_profile_id=candidate_profile_id,
        analysis_id=analysis_id,
        resume_version_id=resume_version_id,
        context_type=context_type,
        context_snapshot=context_snapshot,
        source_fingerprint=source_fingerprint,
        target_role=target_role,
        company=company,
        configuration=configuration,
        status="ready",
        generation_status="completed_with_warnings" if warnings else "completed",
        primary_question_count=primary_question_count,
        provider=provider,
        model=model,
        prompt_version=prompt_version,
        warnings=warnings,
    )
    session.add(iv_session)
    session.flush()

    questions: list[InterviewQuestion] = []
    answers: list[InterviewAnswer] = []
    for item in questions_payloads:
        q = InterviewQuestion(
            user_id=user_id,
            session_id=iv_session.id,
            **item,
        )
        session.add(q)
        session.flush()
        questions.append(q)

        ans = InterviewAnswer(
            user_id=user_id,
            session_id=iv_session.id,
            question_id=q.id,
            answer_text="",
            answer_status="unanswered",
            revision=1,
        )
        session.add(ans)
        answers.append(ans)

    if questions:
        iv_session.current_question_id = questions[0].id
    session.flush()
    return iv_session, questions, answers


def get_session_bundle_for_user(
    session: Session,
    user_id: UUID,
    session_id: UUID,
) -> tuple[InterviewSession, list[InterviewQuestion], dict[UUID, InterviewAnswer]] | None:
    iv_session = session.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == user_id,
        )
    )
    if iv_session is None:
        return None
    questions = list(
        session.scalars(
            select(InterviewQuestion)
            .where(
                InterviewQuestion.session_id == iv_session.id,
                InterviewQuestion.user_id == user_id,
            )
            .order_by(InterviewQuestion.sequence_number.asc(), InterviewQuestion.created_at.asc())
        ).all()
    )
    answers_list = list(
        session.scalars(
            select(InterviewAnswer).where(
                InterviewAnswer.session_id == iv_session.id,
                InterviewAnswer.user_id == user_id,
            )
        ).all()
    )
    answers_by_q = {a.question_id: a for a in answers_list}
    return iv_session, questions, answers_by_q


def list_sessions_for_user(
    session: Session,
    user_id: UUID,
    *,
    limit: int = 20,
    offset: int = 0,
    status_filter: str | None = None,
) -> tuple[list[InterviewSession], int]:
    base_where = [InterviewSession.user_id == user_id]
    if status_filter:
        base_where.append(InterviewSession.status == status_filter)

    total = int(
        session.scalar(select(func.count()).select_from(InterviewSession).where(*base_where)) or 0
    )
    rows = list(
        session.scalars(
            select(InterviewSession)
            .where(*base_where)
            .order_by(InterviewSession.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return rows, total


def add_followup_question(
    session: Session,
    *,
    user_id: UUID,
    iv_session: InterviewSession,
    parent_question_id: UUID,
    sequence_number: int,
    question_text: str,
    category: str,
    difficulty: str,
    topic: str,
    expected_concepts: list[str],
    evaluation_criteria: list[str],
    generation_metadata: dict,
) -> tuple[InterviewQuestion, InterviewAnswer]:
    q = InterviewQuestion(
        user_id=user_id,
        session_id=iv_session.id,
        sequence_number=sequence_number,
        question_text=question_text,
        category=category,
        difficulty=difficulty,
        topic=topic,
        source_references={"parent_question_id": str(parent_question_id)},
        expected_concepts=expected_concepts,
        evaluation_criteria=evaluation_criteria,
        parent_question_id=parent_question_id,
        is_followup=True,
        generation_metadata=generation_metadata,
    )
    session.add(q)
    session.flush()

    ans = InterviewAnswer(
        user_id=user_id,
        session_id=iv_session.id,
        question_id=q.id,
        answer_text="",
        answer_status="unanswered",
        revision=1,
    )
    session.add(ans)
    iv_session.followup_count += 1
    iv_session.current_question_id = q.id
    iv_session.revision += 1
    session.flush()
    return q, ans


def delete_session_for_user(session: Session, user_id: UUID, session_id: UUID) -> bool:
    iv_session = session.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == user_id,
        )
    )
    if iv_session is None:
        return False
    session.delete(iv_session)
    session.flush()
    return True


def list_adaptive_decisions_for_session(
    session: Session,
    user_id: UUID,
    session_id: UUID,
) -> list[InterviewAdaptiveDecision]:
    return list(
        session.scalars(
            select(InterviewAdaptiveDecision)
            .where(
                InterviewAdaptiveDecision.session_id == session_id,
                InterviewAdaptiveDecision.user_id == user_id,
            )
            .order_by(InterviewAdaptiveDecision.created_at.asc())
        ).all()
    )


def get_adaptive_decision_by_trigger(
    session: Session,
    user_id: UUID,
    session_id: UUID,
    triggering_answer_id: UUID,
) -> InterviewAdaptiveDecision | None:
    return session.scalar(
        select(InterviewAdaptiveDecision).where(
            InterviewAdaptiveDecision.session_id == session_id,
            InterviewAdaptiveDecision.user_id == user_id,
            InterviewAdaptiveDecision.triggering_answer_id == triggering_answer_id,
        )
    )


def utc_now() -> datetime:
    return datetime.now(UTC)
