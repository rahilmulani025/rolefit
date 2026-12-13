from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.ai.providers.base import AIUsageMetadata, StructuredGenerationResult
from app.ai.schemas.evaluation import (
    AnswerEvaluationBatch,
    AnswerEvaluationDraft,
    ConceptAssessmentDraft,
    CriterionAssessmentDraft,
)
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings, get_settings
from app.main import create_app
from app.services.interview import answer_evaluator, evaluation_service
from app.services.interview.evaluation_rubrics import RUBRIC_REGISTRY, get_rubric_for_category
from app.services.interview.evaluation_scoring import (
    compute_answer_weighted_score,
    compute_report_metrics,
)
from app.services.interview.evaluation_validator import validate_answer_evaluation_draft

USER_A = UUID("d9b60b49-91da-46c0-b323-7c765c8d342a")
USER_B = UUID("66f9e860-1074-4982-aa73-d891fdb98136")


def _test_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=None,
        supabase_url="https://example.supabase.co",
        supabase_publishable_key="sb_publishable_test_key",
        cors_allowed_origins=["http://localhost:3000"],
        groq_api_key="gsk_test",
        groq_model="openai/gpt-oss-120b",
    )


def test_rubric_weights_sum_to_100_and_scoring_math() -> None:
    for rubric in RUBRIC_REGISTRY.values():
        assert sum(c.weight for c in rubric.criteria) == 100

    tech_rubric = get_rubric_for_category("technical")
    criteria = [
        CriterionAssessmentDraft(
            criterion_id="technical_accuracy",
            rating=100,
            applicable=True,
            explanation="Accurate.",
        ),
        CriterionAssessmentDraft(
            criterion_id="completeness",
            rating=80,
            applicable=True,
            explanation="Mostly complete.",
        ),
        CriterionAssessmentDraft(
            criterion_id="relevance",
            rating=75,
            applicable=True,
            explanation="Relevant.",
        ),
        CriterionAssessmentDraft(
            criterion_id="clarity_and_structure",
            rating=100,
            applicable=True,
            explanation="Clear.",
        ),
        CriterionAssessmentDraft(
            criterion_id="practical_reasoning",
            rating=0,
            applicable=False,
            explanation="Not applicable to definition question.",
        ),
    ]
    # Applicable weights: 35+25+20+15 = 95.
    # Normalized: (100*35 + 80*25 + 75*20 + 100*15) / 95 = 8500/95 = 89.47
    computed = compute_answer_weighted_score(criterion_assessments=criteria, rubric=tech_rubric)
    assert computed.weighted_score == 89.47


def test_validator_strips_hallucinated_excerpts_and_rejects_bad_criteria() -> None:
    rubric = get_rubric_for_category("technical")
    draft = AnswerEvaluationDraft(
        question_id="q1",
        criterion_assessments=[
            CriterionAssessmentDraft(
                criterion_id="technical_accuracy",
                rating=75,
                explanation="Good.",
                evidence_references=["FastAPI uses Pydantic", "Invented quote not in answer"],
            ),
            CriterionAssessmentDraft(
                criterion_id="completeness",
                rating=50,
                explanation="Partial.",
            ),
            CriterionAssessmentDraft(
                criterion_id="relevance",
                rating=100,
                explanation="On topic.",
            ),
            CriterionAssessmentDraft(
                criterion_id="clarity_and_structure",
                rating=75,
                explanation="Clear.",
            ),
            CriterionAssessmentDraft(
                criterion_id="practical_reasoning",
                rating=50,
                explanation="Reasonable.",
            ),
        ],
        concept_assessments=[
            ConceptAssessmentDraft(
                concept="Pydantic validation",
                status="demonstrated",
                explanation="Mentioned Pydantic.",
                evidence_excerpt="FastAPI uses Pydantic",
            )
        ],
        concise_feedback="Solid explanation of FastAPI validation.",
        suggested_answer="FastAPI uses Pydantic models for request validation.",
    )
    validated = validate_answer_evaluation_draft(
        draft=draft,
        rubric=rubric,
        submitted_answer="FastAPI uses Pydantic for request validation.",
    )
    assert validated.errors == []
    assert validated.evidence_references == ["FastAPI uses Pydantic"]
    assert any(
        "unverified answer excerpt" in lim.lower() for lim in validated.assessment_limitations
    )


def test_report_metrics_coverage_and_followup_separation() -> None:
    q1, q2, q3, q4 = uuid4(), uuid4(), uuid4(), uuid4()
    items = [
        {
            "question_id": q1,
            "category": "technical",
            "is_followup": False,
            "answer_status": "submitted",
        },
        {
            "question_id": q2,
            "category": "technical",
            "is_followup": True,
            "answer_status": "submitted",
        },
        {
            "question_id": q3,
            "category": "behavioral",
            "is_followup": False,
            "answer_status": "submitted",
        },
        {
            "question_id": q4,
            "category": "role_specific",
            "is_followup": False,
            "answer_status": "skipped",
        },
    ]
    evals = {
        str(q1): {"status": "completed", "weighted_score": 80.0},
        str(q2): {
            "status": "completed",
            "weighted_score": 100.0,
        },  # Follow-up must not inflate primary
        str(q3): {"status": "completed", "weighted_score": 60.0},
    }
    metrics = compute_report_metrics(session_items=items, evaluations_by_qid=evals)
    assert metrics["primary_answer_quality"] == 70.0
    assert metrics["primary_answer_coverage"] == 66.67
    assert metrics["primary_coverage_adjusted_score"] == 46.67
    assert metrics["followup_answer_quality"] == 100.0


def test_evaluation_endpoints_lifecycle_partial_retry_idempotency_and_rls(monkeypatch) -> None:
    now = datetime.now(UTC)
    session_id = uuid4()
    q1_id, q2_id, q3_id = uuid4(), uuid4(), uuid4()

    state: dict = {"runs": {}, "evals": {}, "reports": {}}

    fake_session = SimpleNamespace(
        id=session_id,
        user_id=USER_A,
        status="completed",
        context_type="job_analysis",
        target_role="Backend Engineer",
        company="Acme Labs",
        configuration={"interview_type": "mixed", "difficulty": "intermediate"},
    )
    fake_bundle = {
        "session_id": session_id,
        "status": "completed",
        "context_type": "job_analysis",
        "target_role": "Backend Engineer",
        "company": "Acme Labs",
        "context_snapshot": {},
        "items": [
            {
                "question_id": q1_id,
                "sequence_number": 1,
                "question_text": "Explain FastAPI dependency injection.",
                "category": "technical",
                "difficulty": "intermediate",
                "topic": "FastAPI",
                "is_followup": False,
                "answer_text": "FastAPI Depends injects database sessions per request.",
                "answer_status": "submitted",
                "expected_concepts": ["Depends"],
                "evaluation_criteria": ["Accuracy"],
            },
            {
                "question_id": q2_id,
                "sequence_number": 2,
                "question_text": "Describe a production bug you solved.",
                "category": "behavioral",
                "difficulty": "intermediate",
                "topic": "Debugging",
                "is_followup": False,
                "answer_text": "I isolated a slow SQL query and added an index.",
                "answer_status": "submitted",
                "expected_concepts": ["Root cause"],
                "evaluation_criteria": ["Ownership"],
            },
            {
                "question_id": q3_id,
                "sequence_number": 3,
                "question_text": "How do you use Docker?",
                "category": "role_specific",
                "difficulty": "intermediate",
                "topic": "Docker",
                "is_followup": False,
                "answer_text": "",
                "answer_status": "skipped",
                "expected_concepts": [],
                "evaluation_criteria": [],
            },
        ],
    }

    class FakeSession:
        def commit(self) -> None:
            pass

    fake_db = FakeSession()

    from app.repositories import candidate_profiles as cp_repo
    from app.repositories import evaluations as eval_repo
    from app.repositories import interviews as iv_repo

    monkeypatch.setattr(cp_repo, "record_ai_usage_log", lambda *_a, **_kw: None)
    monkeypatch.setattr(
        iv_repo,
        "get_session_bundle_for_user",
        lambda _s, uid, sid: (
            (fake_session, [], {}) if uid == USER_A and sid == session_id else None
        ),
    )
    monkeypatch.setattr(
        evaluation_service,
        "get_evaluation_input_bundle",
        lambda _s, user_id, session_id: fake_bundle,
    )
    monkeypatch.setattr(
        eval_repo,
        "get_run_by_fingerprint",
        lambda _s, uid, sid, fp: next(
            (
                r
                for r in state["runs"].values()
                if r.user_id == uid and r.session_id == sid and r.source_fingerprint == fp
            ),
            None,
        ),
    )
    monkeypatch.setattr(
        eval_repo,
        "get_latest_run_for_session",
        lambda _s, uid, sid: next(
            (r for r in state["runs"].values() if r.user_id == uid and r.session_id == sid),
            None,
        ),
    )
    monkeypatch.setattr(
        eval_repo,
        "next_evaluation_version",
        lambda _s, uid, sid: (
            sum(1 for r in state["runs"].values() if r.user_id == uid and r.session_id == sid) + 1
        ),
    )

    def fake_create_run(_s, **kwargs):
        rid = uuid4()
        run = SimpleNamespace(
            id=rid,
            evaluated_answer_count=0,
            failed_answer_count=0,
            revision=1,
            completed_at=None,
            created_at=now,
            updated_at=now,
            **kwargs,
        )
        state["runs"][rid] = run
        return run

    monkeypatch.setattr(eval_repo, "create_evaluation_run", fake_create_run)
    monkeypatch.setattr(
        eval_repo,
        "get_run_for_user",
        lambda _s, uid, eid: (
            state["runs"][eid]
            if eid in state["runs"] and state["runs"][eid].user_id == uid
            else None
        ),
    )
    monkeypatch.setattr(
        eval_repo,
        "list_answer_evaluations_for_run",
        lambda _s, uid, eid: [
            e for e in state["evals"].values() if e.user_id == uid and e.evaluation_run_id == eid
        ],
    )

    def fake_upsert_eval(_s, **kwargs):
        key = (kwargs["evaluation_run_id"], kwargs["question_id"])
        rec = SimpleNamespace(
            id=uuid4(),
            user_id=kwargs["user_id"],
            evaluation_run_id=kwargs["evaluation_run_id"],
            session_id=kwargs["session_id"],
            question_id=kwargs["question_id"],
            answer_id=kwargs["answer_id"],
            created_at=now,
            updated_at=now,
            **kwargs["payload"],
        )
        state["evals"][key] = rec
        return rec

    monkeypatch.setattr(eval_repo, "upsert_answer_evaluation", fake_upsert_eval)

    def fake_upsert_report(_s, **kwargs):
        rid = kwargs["evaluation_run_id"]
        rep = SimpleNamespace(
            id=uuid4(),
            user_id=kwargs["user_id"],
            session_id=kwargs["session_id"],
            evaluation_run_id=rid,
            report_version=kwargs["report_version"],
            scoring_methodology_version=kwargs["scoring_methodology_version"],
            primary_answer_quality=kwargs["metrics"]["primary_answer_quality"],
            primary_answer_coverage=kwargs["metrics"]["primary_answer_coverage"],
            primary_coverage_adjusted_score=kwargs["metrics"]["primary_coverage_adjusted_score"],
            followup_answer_quality=kwargs["metrics"]["followup_answer_quality"],
            category_scores=kwargs["metrics"]["category_scores"],
            completion_statistics=kwargs["metrics"]["completion_statistics"],
            evaluation_coverage=kwargs["metrics"]["evaluation_coverage"],
            strengths=kwargs["synthesis"]["strengths"],
            improvement_areas=kwargs["synthesis"]["improvement_areas"],
            preparation_plan=kwargs["synthesis"]["preparation_plan"],
            assessment_limitations=kwargs["synthesis"]["assessment_limitations"],
            created_at=now,
        )
        state["reports"][rid] = rep
        return rep

    monkeypatch.setattr(eval_repo, "upsert_performance_report", fake_upsert_report)
    monkeypatch.setattr(
        eval_repo,
        "get_report_by_run",
        lambda _s, uid, eid: (
            state["reports"].get(eid)
            if eid in state["reports"] and state["reports"][eid].user_id == uid
            else None
        ),
    )
    monkeypatch.setattr(
        eval_repo,
        "list_reports_for_user",
        lambda _s, uid, **_kw: (
            [
                (r, fake_session, state["runs"][r.evaluation_run_id])
                for r in state["reports"].values()
                if r.user_id == uid
            ],
            sum(1 for r in state["reports"].values() if r.user_id == uid),
        ),
    )

    ai_calls = {"count": 0}

    def fake_ai(_self, _req, allow_fallback=False):
        ai_calls["count"] += 1
        if ai_calls["count"] == 1:
            # Return ONLY q1 on first attempt to simulate partial failure on q2
            batch = AnswerEvaluationBatch(
                evaluations=[
                    AnswerEvaluationDraft(
                        question_id=str(q1_id),
                        criterion_assessments=[
                            CriterionAssessmentDraft(criterion_id=c, rating=80, explanation="Good.")
                            for c in (
                                "technical_accuracy",
                                "completeness",
                                "relevance",
                                "clarity_and_structure",
                                "practical_reasoning",
                            )
                        ],
                        concise_feedback="Good FastAPI explanation.",
                        suggested_answer="FastAPI Depends manages request-scoped dependencies.",
                        study_topics=["FastAPI Depends"],
                    )
                ]
            )
        else:
            # Retry evaluates only q2
            batch = AnswerEvaluationBatch(
                evaluations=[
                    AnswerEvaluationDraft(
                        question_id=str(q2_id),
                        criterion_assessments=[
                            CriterionAssessmentDraft(criterion_id=c, rating=75, explanation="Good.")
                            for c in (
                                "relevance",
                                "situation_and_task",
                                "actions_and_ownership",
                                "results_and_reflection",
                                "clarity_and_structure",
                            )
                        ],
                        concise_feedback="Clear debugging story.",
                        suggested_answer="Describe query plan analysis and index impact.",
                        study_topics=["SQL Indexing"],
                    )
                ]
            )
        return SimpleNamespace(
            result=StructuredGenerationResult(
                provider="groq",
                model="openai/gpt-oss-120b",
                parsed=batch,
                usage=AIUsageMetadata(input_tokens=400, output_tokens=200, latency_ms=600),
            ),
            retry_count=0,
        )

    from app.ai.service import AIService

    monkeypatch.setattr(AIService, "generate_structured", fake_ai)
    _ = answer_evaluator  # ensure module imported

    app = create_app(_test_settings())
    fastapi_app = app.app
    active_user = {
        "user": AuthenticatedUser(id=USER_A, email="a@example.com", initial_name="User A")
    }

    @contextmanager
    def _dummy_db():
        yield fake_db

    def _override_db():
        with _dummy_db() as s:
            yield s

    fastapi_app.dependency_overrides[require_user] = lambda: active_user["user"]
    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_settings] = _test_settings
    client = TestClient(app)

    # 1. Consent required
    assert (
        client.post(
            f"/api/v1/interview-sessions/{session_id}/evaluations",
            json={"consent_external_ai": False},
        ).status_code
        == 400
    )

    # 2. First run -> partially_completed (q1 ok, q2 omitted/failed, q3 skipped)
    res1 = client.post(
        f"/api/v1/interview-sessions/{session_id}/evaluations",
        json={"consent_external_ai": True},
    )
    assert res1.status_code == 201
    run_data = res1.json()
    run_id = run_data["id"]
    assert run_data["status"] == "partially_completed"
    assert run_data["evaluated_answer_count"] == 1
    assert run_data["failed_answer_count"] == 1

    # 3. Retry failed answer -> completed (both q1 and q2 evaluated!)
    retry_res = client.post(
        f"/api/v1/interview-evaluations/{run_id}/retry",
        json={"consent_external_ai": True},
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["status"] == "completed"
    assert retry_res.json()["evaluated_answer_count"] == 2
    assert retry_res.json()["report"]["primary_answer_coverage"] == 66.67

    # 4. Idempotency -> second POST does not trigger AI call
    calls_before = ai_calls["count"]
    res_idem = client.post(
        f"/api/v1/interview-sessions/{session_id}/evaluations",
        json={"consent_external_ai": True},
    )
    assert res_idem.status_code == 201
    assert ai_calls["count"] == calls_before

    # 5. Performance overview
    ov = client.get("/api/v1/performance/overview")
    assert ov.status_code == 200
    assert ov.json()["evaluated_interviews_count"] == 1

    # 6. Cross-account denial (USER_B)
    active_user["user"] = AuthenticatedUser(id=USER_B, email="b@example.com", initial_name="User B")
    assert client.get(f"/api/v1/interview-evaluations/{run_id}").status_code == 404
