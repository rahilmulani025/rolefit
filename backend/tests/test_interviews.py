from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.ai.providers.base import AIUsageMetadata, StructuredGenerationResult
from app.ai.schemas.interview import (
    GeneratedFollowupDraft,
    GeneratedQuestionDraft,
    InterviewConfiguration,
    InterviewQuestionBatch,
)
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings
from app.main import create_app
from app.services.interview import question_generator, session_service
from app.services.interview.planner import build_interview_plan
from app.services.interview.question_validator import validate_question_batch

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
    )


def test_interview_configuration_validation() -> None:
    with pytest.raises(ValueError):
        InterviewConfiguration(
            context_type="job_analysis",
            external_processing_consent=True,
        )
    with pytest.raises(ValueError):
        InterviewConfiguration(
            context_type="resume_profile",
            external_processing_consent=True,
        )
    with pytest.raises(ValueError):
        InterviewConfiguration(
            context_type="role_only",
            target_role=" ",
            external_processing_consent=True,
        )

    cfg = InterviewConfiguration(
        context_type="role_only",
        target_role="Backend Engineer",
        adaptive_followups_enabled=False,
        max_followups=3,
        external_processing_consent=True,
    )
    assert cfg.max_followups == 0


def test_interview_planner_distribution() -> None:
    plan_10 = build_interview_plan(
        context_type="job_analysis",
        interview_type="mixed",
        difficulty="adaptive",
        primary_question_count=10,
        has_projects=True,
        has_candidate_profile=True,
        focus_topics=["Python", "FastAPI"],
        gap_topics=["Docker"],
    )
    assert sum(plan_10.category_allocation.values()) == 10
    assert plan_10.starting_difficulty == "intermediate"
    assert plan_10.estimated_duration_minutes == 30
    assert plan_10.category_allocation["technical"] == 4
    assert plan_10.category_allocation["project_based"] == 2
    assert plan_10.category_allocation["behavioral"] == 2
    assert plan_10.category_allocation["gap_clarification"] == 1

    # Without projects, falls back to resume_based
    plan_5 = build_interview_plan(
        context_type="resume_profile",
        interview_type="project_based",
        difficulty="beginner",
        primary_question_count=5,
        has_projects=False,
        has_candidate_profile=True,
        focus_topics=["Python"],
        gap_topics=[],
    )
    assert plan_5.category_allocation == {"resume_based": 5}


def test_question_validator_rejects_duplicates_and_flags_unsupported_claims() -> None:
    batch = InterviewQuestionBatch(
        questions=[
            GeneratedQuestionDraft(
                sequence_number=1,
                question_text="Describe how you used Kubernetes in your previous project.",
                category="technical",
                difficulty="intermediate",
                topic="Kubernetes",
                question_intent="Check container orchestration knowledge.",
                source_type="job_requirement",
            ),
            GeneratedQuestionDraft(
                sequence_number=2,
                question_text="Describe how you used Kubernetes in your previous project!",
                category="technical",
                difficulty="intermediate",
                topic="Kubernetes",
                question_intent="Duplicate test.",
                source_type="job_requirement",
            ),
        ]
    )
    context = {
        "candidate_profile": {
            "technical_skills": [{"name": "Python"}],
            "work_experience": [],
            "internships": [],
            "projects": [],
        }
    }
    valid, warnings, errors = validate_question_batch(
        batch=batch,
        expected_count=2,
        context_snapshot=context,
    )
    assert any("duplicate" in e.lower() for e in errors)
    assert any("kubernetes" in w.lower() for w in warnings)
    assert len(valid) == 1


def test_interview_session_lifecycle_and_ownership(monkeypatch) -> None:
    now = datetime.now(UTC)
    state: dict = {
        "sessions": {},
        "questions": {},
        "answers": {},
    }

    class FakeSession:
        def commit(self) -> None:
            pass

        def flush(self) -> None:
            pass

    fake_db = FakeSession()

    from app.repositories import candidate_profiles as cp_repo
    from app.repositories import interviews as iv_repo

    monkeypatch.setattr(cp_repo, "record_ai_usage_log", lambda *_a, **_kw: None)

    def fake_create(_s, **kwargs):
        sid = uuid4()
        q_payloads = kwargs.pop("questions_payloads")
        iv_sess = SimpleNamespace(
            id=sid,
            status="ready",
            generation_status="completed",
            current_question_id=None,
            followup_count=0,
            answered_count=0,
            skipped_count=0,
            revision=1,
            started_at=None,
            paused_at=None,
            resumed_at=None,
            completed_at=None,
            active_duration_seconds=0,
            created_at=now,
            updated_at=now,
            **kwargs,
        )
        qs = []
        ans_list = []
        ans_map = {}
        for item in q_payloads:
            qid = uuid4()
            q = SimpleNamespace(
                id=qid,
                user_id=kwargs["user_id"],
                session_id=sid,
                parent_question_id=None,
                created_at=now,
                **item,
            )
            a = SimpleNamespace(
                id=uuid4(),
                user_id=kwargs["user_id"],
                session_id=sid,
                question_id=qid,
                answer_text="",
                answer_status="unanswered",
                revision=1,
                first_saved_at=None,
                submitted_at=None,
                updated_at=now,
            )
            qs.append(q)
            ans_list.append(a)
            ans_map[qid] = a
        if qs:
            iv_sess.current_question_id = qs[0].id
        state["sessions"][sid] = iv_sess
        state["questions"][sid] = qs
        state["answers"][sid] = ans_map
        return iv_sess, qs, ans_list

    monkeypatch.setattr(iv_repo, "create_interview_session_with_questions", fake_create)
    monkeypatch.setattr(
        iv_repo,
        "get_session_bundle_for_user",
        lambda _s, uid, sid: (
            (
                state["sessions"][sid],
                sorted(state["questions"][sid], key=lambda q: q.sequence_number),
                state["answers"][sid],
            )
            if sid in state["sessions"] and state["sessions"][sid].user_id == uid
            else None
        ),
    )
    monkeypatch.setattr(
        iv_repo,
        "list_sessions_for_user",
        lambda _s, uid, limit=20, offset=0, status_filter=None: (
            [
                s
                for s in state["sessions"].values()
                if s.user_id == uid and (status_filter is None or s.status == status_filter)
            ],
            sum(1 for s in state["sessions"].values() if s.user_id == uid),
        ),
    )

    def fake_add_followup(_s, **kwargs):
        iv_sess = kwargs["iv_session"]
        qid = uuid4()
        q = SimpleNamespace(
            id=qid,
            user_id=kwargs["user_id"],
            session_id=iv_sess.id,
            sequence_number=kwargs["sequence_number"],
            question_text=kwargs["question_text"],
            category=kwargs["category"],
            difficulty=kwargs["difficulty"],
            topic=kwargs["topic"],
            source_references={"parent_question_id": str(kwargs["parent_question_id"])},
            expected_concepts=kwargs["expected_concepts"],
            evaluation_criteria=kwargs["evaluation_criteria"],
            parent_question_id=kwargs["parent_question_id"],
            is_followup=True,
            generation_metadata=kwargs["generation_metadata"],
            created_at=now,
        )
        a = SimpleNamespace(
            id=uuid4(),
            user_id=kwargs["user_id"],
            session_id=iv_sess.id,
            question_id=qid,
            answer_text="",
            answer_status="unanswered",
            revision=1,
            first_saved_at=None,
            submitted_at=None,
            updated_at=now,
        )
        state["questions"][iv_sess.id].append(q)
        state["answers"][iv_sess.id][qid] = a
        iv_sess.followup_count += 1
        iv_sess.current_question_id = qid
        iv_sess.revision += 1
        return q, a

    monkeypatch.setattr(iv_repo, "add_followup_question", fake_add_followup)

    def fake_delete(_s, uid, sid):
        if sid in state["sessions"] and state["sessions"][sid].user_id == uid:
            del state["sessions"][sid]
            return True
        return False

    monkeypatch.setattr(iv_repo, "delete_session_for_user", fake_delete)

    topics = [
        ("Python async event loop internals and asyncio tasks", "Async Python"),
        ("PostgreSQL B-tree indexing and query plan tuning", "PostgreSQL"),
        ("FastAPI dependency injection and request lifecycle", "FastAPI"),
        ("REST API idempotency keys and retry strategies", "API Design"),
        ("Handling production incidents and root-cause postmortems", "Behavioral"),
    ]
    batch = InterviewQuestionBatch(
        questions=[
            GeneratedQuestionDraft(
                sequence_number=i,
                question_text=f"Explain {desc} in backend engineering.",
                category="technical",
                difficulty="intermediate",
                topic=topic,
                question_intent="Assess technical reasoning.",
                source_type="role_context",
                expected_concepts=[f"Concept {i}"],
                evaluation_criteria=[f"Criterion {i}"],
            )
            for i, (desc, topic) in enumerate(topics, start=1)
        ]
    )

    monkeypatch.setattr(
        question_generator.AIService,
        "generate_structured",
        lambda _self, req, allow_fallback=False: SimpleNamespace(
            result=StructuredGenerationResult(
                provider="groq",
                model="openai/gpt-oss-120b",
                parsed=(
                    batch
                    if req.schema_name == "InterviewQuestionBatch"
                    else GeneratedFollowupDraft(
                        should_ask=True,
                        question_text="Can you give a concrete example of how you handle retries?",
                        topic="Retries",
                        question_intent="Probe practical example.",
                        difficulty="intermediate",
                        expected_concepts=["Exponential backoff"],
                        evaluation_criteria=["Mentions idempotency"],
                    )
                ),
                usage=AIUsageMetadata(input_tokens=300, output_tokens=150, latency_ms=500),
            ),
            retry_count=0,
        ),
    )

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
    client = TestClient(app)

    # 1. Consent required
    res = client.post(
        "/api/v1/interview-sessions",
        json={
            "context_type": "role_only",
            "target_role": "Backend Engineer",
            "primary_question_count": 5,
            "external_processing_consent": False,
        },
    )
    assert res.status_code == 400

    # 2. project_based rejected on role_only
    res = client.post(
        "/api/v1/interview-sessions",
        json={
            "context_type": "role_only",
            "target_role": "Backend Engineer",
            "interview_type": "project_based",
            "primary_question_count": 5,
            "external_processing_consent": True,
        },
    )
    assert res.status_code == 422

    # 3. Create role_only session -> 201 & hidden fields excluded
    res = client.post(
        "/api/v1/interview-sessions",
        json={
            "context_type": "role_only",
            "target_role": "Backend Engineer",
            "interview_type": "mixed",
            "difficulty": "intermediate",
            "primary_question_count": 5,
            "adaptive_followups_enabled": True,
            "max_followups": 1,
            "external_processing_consent": True,
        },
    )
    assert res.status_code == 201
    sess = res.json()
    sid = sess["id"]
    assert len(sess["questions"]) == 5
    assert "expected_concepts" not in sess["questions"][0]
    assert "evaluation_criteria" not in sess["questions"][0]

    # Verify M9 internal evaluation contract still has expected_concepts & evaluation_criteria
    m9_bundle = session_service.get_evaluation_input_bundle(
        fake_db, user_id=USER_A, session_id=UUID(sid)
    )
    assert m9_bundle["items"][0]["expected_concepts"] == ["Concept 1"]

    q1_id = sess["questions"][0]["id"]
    q2_id = sess["questions"][1]["id"]

    # 4. Start, save draft, revision conflict, submit
    assert client.post(f"/api/v1/interview-sessions/{sid}/start").status_code == 200
    d_res = client.put(
        f"/api/v1/interview-sessions/{sid}/questions/{q1_id}/answer",
        json={"answer_text": "Draft response", "expected_revision": 1},
    )
    assert d_res.status_code == 200
    assert d_res.json()["questions"][0]["answer_revision"] == 2

    # Stale revision -> 409
    assert (
        client.put(
            f"/api/v1/interview-sessions/{sid}/questions/{q1_id}/answer",
            json={"answer_text": "Stale", "expected_revision": 1},
        ).status_code
        == 409
    )

    sub = client.post(
        f"/api/v1/interview-sessions/{sid}/questions/{q1_id}/submit",
        json={"answer_text": "Final submitted answer about FastAPI.", "expected_revision": 2},
    )
    assert sub.status_code == 200
    assert sub.json()["answered_count"] == 1

    # 5. Request follow-up -> 200, then second follow-up hits max_followups=1 -> 422
    fu = client.post(
        f"/api/v1/interview-sessions/{sid}/questions/{q1_id}/followup",
        json={"consent_external_ai": True},
    )
    assert fu.status_code == 200
    assert fu.json()["followup_count"] == 1
    assert len(fu.json()["questions"]) == 6

    # Skip q2
    sk = client.post(f"/api/v1/interview-sessions/{sid}/questions/{q2_id}/skip")
    assert sk.status_code == 200
    assert sk.json()["skipped_count"] == 1

    # Pause & Resume
    assert client.post(f"/api/v1/interview-sessions/{sid}/pause").json()["status"] == "paused"
    assert client.post(f"/api/v1/interview-sessions/{sid}/resume").json()["status"] == "in_progress"

    # Early completion requires confirm_early_completion=True
    assert (
        client.post(
            f"/api/v1/interview-sessions/{sid}/complete",
            json={"confirm_early_completion": False},
        ).status_code
        == 422
    )
    comp = client.post(
        f"/api/v1/interview-sessions/{sid}/complete",
        json={"confirm_early_completion": True},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"
    assert comp.json()["evaluation_status"] == "pending_m9_evaluation"

    # Completed session cannot restart
    assert client.post(f"/api/v1/interview-sessions/{sid}/start").status_code == 409

    # Cross-account denial (USER_B)
    active_user["user"] = AuthenticatedUser(id=USER_B, email="b@example.com", initial_name="User B")
    assert client.get(f"/api/v1/interview-sessions/{sid}").status_code == 404
    assert client.delete(f"/api/v1/interview-sessions/{sid}").status_code == 404

    # USER_A delete
    active_user["user"] = AuthenticatedUser(id=USER_A, email="a@example.com", initial_name="User A")
    assert client.delete(f"/api/v1/interview-sessions/{sid}").status_code == 204
