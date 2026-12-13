import struct
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from app.ai.exceptions import AIProviderError
from app.ai.schemas.interview import (
    GeneratedQuestionDraft,
    InterviewConfiguration,
    InterviewQuestionBatch,
    QuestionSourceRef,
)
from app.core.errors import ApiError
from app.core.settings import Settings
from app.models.evaluation import InterviewEvaluationRun, PerformanceReport
from app.models.interview import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
)
from app.services.interview import evaluation_service
from app.services.interview.adaptive_engine import (
    ADAPTIVE_POLICY_VERSION,
    evaluate_adaptive_policy,
    maybe_apply_adaptive_difficulty,
)
from app.services.interview.context_builder import build_interview_context_snapshot
from app.services.speech.audio_validation import validate_audio_upload
from app.services.speech.schemas import TranscriptionResponse
from app.services.speech.transcription_service import (
    get_speech_capabilities,
    transcribe_question_audio,
)


def _make_wav(duration_seconds: float = 1.0, sample_rate: int = 8000) -> bytes:
    num_samples = int(duration_seconds * sample_rate)
    data_size = num_samples * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        data_size,
    )
    return header + (b"\x00" * data_size)


def test_speech_capabilities_reflect_settings() -> None:
    s_on = Settings(
        stt_enabled=True, groq_api_key="gsk_test_123", groq_stt_model="whisper-large-v3-turbo"
    )
    cap_on = get_speech_capabilities(s_on)
    assert cap_on.enabled is True
    assert cap_on.provider == "groq"
    assert cap_on.model == "whisper-large-v3-turbo"
    assert "webm" in cap_on.supported_formats

    s_off = Settings(stt_enabled=True, groq_api_key=None)
    assert get_speech_capabilities(s_off).enabled is False


def test_audio_validation_containers_limits_and_errors() -> None:
    wav = _make_wav(1.5)
    v_wav = validate_audio_upload(wav, max_audio_mb=10, max_duration_seconds=180)
    assert v_wav.detected_format == "wav"
    assert v_wav.duration_seconds == 1.5

    v_webm = validate_audio_upload(
        b"\x1a\x45\xdf\xa3" + b"\x00" * 32, max_audio_mb=10, max_duration_seconds=180
    )
    assert v_webm.detected_format == "webm"

    v_ogg = validate_audio_upload(b"OggS" + b"\x00" * 32, max_audio_mb=10, max_duration_seconds=180)
    assert v_ogg.detected_format == "ogg"

    with pytest.raises(ApiError) as empty_err:
        validate_audio_upload(b"", max_audio_mb=10, max_duration_seconds=180)
    assert empty_err.value.code == "empty_audio_recording"

    with pytest.raises(ApiError) as bad_err:
        validate_audio_upload(b"NOT_AUDIO_CONTENT_12345", max_audio_mb=10, max_duration_seconds=180)
    assert bad_err.value.code == "unsupported_audio_format"

    with pytest.raises(ApiError) as big_err:
        validate_audio_upload(
            b"\x1a\x45\xdf\xa3" + b"\x00" * (2 * 1024 * 1024),
            max_audio_mb=1,
            max_duration_seconds=180,
        )
    assert big_err.value.status == 413

    with pytest.raises(ApiError) as dur_err:
        validate_audio_upload(_make_wav(5.0), max_audio_mb=10, max_duration_seconds=3)
    assert dur_err.value.code == "audio_duration_exceeded"


def test_transcription_service_ownership_consent_and_provider_handling() -> None:
    uid = uuid4()
    sid = uuid4()
    qid = uuid4()
    settings = Settings(stt_enabled=True, groq_api_key="gsk_test_123")
    db = MagicMock()

    with pytest.raises(ApiError) as consent_err:
        transcribe_question_audio(
            db,
            user_id=uid,
            session_id=sid,
            question_id=qid,
            audio_bytes=_make_wav(1.0),
            consent_external_audio=False,
            client_duration_seconds=1.0,
            language="en",
            settings=settings,
        )
    assert consent_err.value.code == "external_audio_consent_required"

    iv_sess = InterviewSession(
        id=sid,
        user_id=uid,
        status="in_progress",
        context_type="role_only",
        context_snapshot={},
        source_fingerprint="fp",
        target_role="Backend Engineer",
        configuration={},
        primary_question_count=5,
    )
    iv_q = InterviewQuestion(
        id=qid,
        user_id=uid,
        session_id=sid,
        sequence_number=1,
        question_text="Explain FastAPI.",
        category="technical",
        difficulty="intermediate",
        topic="FastAPI",
    )

    mock_transcriber = MagicMock()
    mock_transcriber.transcribe.return_value = TranscriptionResponse(
        transcript="FastAPI uses Pydantic and async/await.",
        detected_language="en",
        audio_duration_seconds=1.0,
        provider="groq",
        model="whisper-large-v3-turbo",
        latency_ms=120,
        warnings=[],
    )

    with (
        patch(
            "app.services.speech.transcription_service.iv_repo.get_session_bundle_for_user",
            return_value=(iv_sess, [iv_q], {}),
        ),
        patch("app.services.speech.transcription_service.cp_repo.record_ai_usage_log") as log_mock,
    ):
        res = transcribe_question_audio(
            db,
            user_id=uid,
            session_id=sid,
            question_id=qid,
            audio_bytes=_make_wav(1.0),
            consent_external_audio=True,
            client_duration_seconds=1.0,
            language="en",
            settings=settings,
            transcriber_override=mock_transcriber,
        )
        assert res.transcript == "FastAPI uses Pydantic and async/await."
        assert log_mock.call_args.kwargs["request_status"] == "succeeded"


def test_adaptive_policy_boundaries_clamping_and_cooldown() -> None:
    d_min = evaluate_adaptive_policy(
        current_difficulty="intermediate", recent_scores=[85.0], answers_since_last_change=1
    )
    assert d_min.changed is False
    assert d_min.reason_code == "insufficient_assessments"

    d_up = evaluate_adaptive_policy(
        current_difficulty="intermediate", recent_scores=[80.0, 82.0], answers_since_last_change=2
    )
    assert d_up.changed is True
    assert d_up.new_difficulty == "advanced"

    d_down = evaluate_adaptive_policy(
        current_difficulty="intermediate", recent_scores=[35.0, 39.0], answers_since_last_change=2
    )
    assert d_down.changed is True
    assert d_down.new_difficulty == "beginner"

    d_mid = evaluate_adaptive_policy(
        current_difficulty="intermediate", recent_scores=[40.0, 79.9], answers_since_last_change=2
    )
    assert d_mid.changed is False
    assert d_mid.reason_code == "score_40_to_80_maintain"

    d_clamp_hi = evaluate_adaptive_policy(
        current_difficulty="advanced", recent_scores=[95.0, 92.0], answers_since_last_change=2
    )
    assert d_clamp_hi.changed is False
    assert d_clamp_hi.reason_code == "clamped_at_advanced"

    d_clamp_lo = evaluate_adaptive_policy(
        current_difficulty="beginner", recent_scores=[10.0, 20.0], answers_since_last_change=2
    )
    assert d_clamp_lo.changed is False
    assert d_clamp_lo.reason_code == "clamped_at_beginner"

    d_cool = evaluate_adaptive_policy(
        current_difficulty="advanced", recent_scores=[20.0, 25.0], answers_since_last_change=1
    )
    assert d_cool.changed is False
    assert d_cool.reason_code == "cooldown_active"


def test_adaptive_engine_replacement_preserves_category_and_degrades_gracefully() -> None:
    uid = uuid4()
    sid = uuid4()
    q1 = InterviewQuestion(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        sequence_number=1,
        question_text="Q1",
        category="technical",
        difficulty="intermediate",
        topic="SQL",
        is_followup=False,
        expected_concepts=[],
        evaluation_criteria=[],
    )
    q2 = InterviewQuestion(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        sequence_number=2,
        question_text="Q2",
        category="technical",
        difficulty="intermediate",
        topic="API",
        is_followup=False,
        expected_concepts=[],
        evaluation_criteria=[],
    )
    q3 = InterviewQuestion(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        sequence_number=3,
        question_text="Q3",
        category="behavioral",
        difficulty="intermediate",
        topic="Ownership",
        is_followup=False,
        expected_concepts=[],
        evaluation_criteria=[],
    )

    a1 = InterviewAnswer(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        question_id=q1.id,
        answer_text="Answer 1",
        answer_status="submitted",
        input_metadata={"formative_assessment": {"weighted_score": 88.0}},
    )
    a2 = InterviewAnswer(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        question_id=q2.id,
        answer_text="Answer 2",
        answer_status="submitted",
        input_metadata={"formative_assessment": {"weighted_score": 86.0}},
    )
    a3 = InterviewAnswer(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        question_id=q3.id,
        answer_text="",
        answer_status="unanswered",
        input_metadata={},
    )

    iv_sess = InterviewSession(
        id=sid,
        user_id=uid,
        status="in_progress",
        context_type="role_only",
        context_snapshot={"target_role": "Backend Engineer", "focus_topics": ["PostgreSQL"]},
        source_fingerprint="fp",
        target_role="Backend Engineer",
        configuration={
            "difficulty": "adaptive",
            "current_difficulty": "intermediate",
            "interview_type": "mixed",
        },
        primary_question_count=3,
        warnings=[],
    )
    settings = Settings(groq_api_key="gsk_test_123")
    db = MagicMock()

    replacement_draft = GeneratedQuestionDraft(
        sequence_number=1,
        question_text="Describe a complex cross-team conflict you resolved.",
        category="behavioral",
        difficulty="advanced",
        topic="Leadership",
        question_intent="Assess cross-team conflict resolution",
        source_type="role_context",
        candidate_evidence_references=[
            QuestionSourceRef(source_type="role_context", excerpt="Backend Engineer")
        ],
        expected_concepts=["stakeholder alignment"],
        evaluation_criteria=["Clear actions and reflection"],
        estimated_answer_duration_seconds=180,
    )
    fake_ai_res = SimpleNamespace(
        parsed=InterviewQuestionBatch(questions=[replacement_draft]),
        usage=SimpleNamespace(
            provider="groq",
            model="openai/gpt-oss-120b",
            input_tokens=100,
            output_tokens=80,
            latency_ms=200,
        ),
        retry_count=0,
    )

    with (
        patch(
            "app.services.interview.adaptive_engine.iv_repo.get_adaptive_decision_by_trigger",
            return_value=None,
        ),
        patch(
            "app.services.interview.adaptive_engine.iv_repo.list_adaptive_decisions_for_session",
            return_value=[],
        ),
        patch(
            "app.services.interview.adaptive_engine.AIService.generate_structured",
            return_value=fake_ai_res,
        ),
        patch("app.services.interview.adaptive_engine.cp_repo.record_ai_usage_log"),
    ):
        dec = maybe_apply_adaptive_difficulty(
            db,
            user_id=uid,
            iv_session=iv_sess,
            questions=[q1, q2, q3],
            answers_by_q={q1.id: a1, q2.id: a2, q3.id: a3},
            triggering_question=q2,
            triggering_answer=a2,
            settings=settings,
        )
        assert dec is not None
        assert dec.policy_version == ADAPTIVE_POLICY_VERSION
        assert dec.application_status == "applied"
        assert dec.new_difficulty == "advanced"
        assert q3.category == "behavioral"
        assert q3.difficulty == "advanced"
        assert q3.question_text == "Describe a complex cross-team conflict you resolved."

    # Provider rate-limit during formative assessment should not fail submission
    a2_uncached = InterviewAnswer(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        question_id=q2.id,
        answer_text="Answer 2",
        answer_status="submitted",
        input_metadata={},
    )
    with (
        patch(
            "app.services.interview.adaptive_engine.iv_repo.get_adaptive_decision_by_trigger",
            return_value=None,
        ),
        patch(
            "app.services.interview.adaptive_engine.evaluate_answer_batch",
            side_effect=AIProviderError("rate_limit_exceeded", "Rate limit"),
        ),
    ):
        dec_fail = maybe_apply_adaptive_difficulty(
            db,
            user_id=uid,
            iv_session=iv_sess,
            questions=[q1, q2, q3],
            answers_by_q={q1.id: a1, q2.id: a2_uncached, q3.id: a3},
            triggering_question=q2,
            triggering_answer=a2_uncached,
            settings=settings,
        )
        assert dec_fail is not None
        assert dec_fail.reason_code == "provider_unavailable_maintain"
        assert len(iv_sess.warnings) >= 1


def test_targeted_topic_reaches_context_snapshot() -> None:
    cfg = InterviewConfiguration(
        context_type="role_only",
        target_role="Backend Engineer",
        focus_topic="PostgreSQL Indexing",
        external_processing_consent=True,
    )
    db = MagicMock()
    snap, *_ = build_interview_context_snapshot(db, user_id=uuid4(), config=cfg)
    assert snap["focus_topic"] == "PostgreSQL Indexing"
    assert snap["focus_topics"][0] == "PostgreSQL Indexing"


def test_failed_evaluation_runs_excluded_from_evaluated_count() -> None:
    uid = uuid4()
    sid = uuid4()
    now = datetime.now(UTC)
    iv_sess = InterviewSession(
        id=sid,
        user_id=uid,
        status="completed",
        target_role="Backend Engineer",
        configuration={"interview_type": "mixed", "difficulty": "intermediate"},
        primary_question_count=5,
    )
    failed_run = InterviewEvaluationRun(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        evaluation_version=1,
        source_fingerprint="fp",
        rubric_version="1.0",
        scoring_methodology_version="interview_score_v1",
        prompt_version="v1",
        provider="groq",
        model="openai/gpt-oss-120b",
        status="failed",
        total_eligible_answers=3,
        evaluated_answer_count=0,
        failed_answer_count=3,
    )
    failed_report = PerformanceReport(
        id=uuid4(),
        user_id=uid,
        session_id=sid,
        evaluation_run_id=failed_run.id,
        report_version=1,
        scoring_methodology_version="interview_score_v1",
        primary_answer_quality=None,
        primary_answer_coverage=60.0,
        primary_coverage_adjusted_score=None,
        followup_answer_quality=None,
        category_scores=[],
        completion_statistics={},
        evaluation_coverage={},
        strengths=[],
        improvement_areas=[],
        preparation_plan=[],
        assessment_limitations=[],
        created_at=now,
    )

    db = MagicMock()
    db.scalar.return_value = 1

    with patch(
        "app.services.interview.evaluation_service.eval_repo.list_reports_for_user",
        return_value=([(failed_report, iv_sess, failed_run)], 1),
    ):
        ov = evaluation_service.get_performance_overview(db, user_id=uid)
        assert ov.evaluated_interviews_count == 0
        assert ov.completed_interviews_count == 1
        assert ov.failed_evaluations_count == 1
        assert ov.awaiting_evaluation_count == 1
        assert ov.average_primary_answer_quality is None
        assert ov.average_primary_answer_coverage == 60.0
        assert ov.latest_report is None
