from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.ai.providers.base import AIUsageMetadata, StructuredGenerationResult
from app.ai.schemas.candidate_profile import (
    CandidateProfileData,
    EducationEntry,
    EvidenceReference,
    ExperienceEntry,
    TechnicalSkill,
)
from app.ai.schemas.job_analysis import (
    ExtractedRequirement,
    JobEvidenceReference,
    JobRequirementsData,
)
from app.ai.schemas.optimization import (
    OptimizationEvidenceRef,
    OptimizationGenerationBatch,
    OptimizationRecommendationDraft,
)
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings
from app.main import create_app
from app.schemas.resume import DetectedSection
from app.services import optimization_service
from app.services.document_transformer import (
    apply_accepted_recommendations,
    build_baseline_document,
    render_document_to_text,
    sanitize_document_for_ai,
)
from app.services.optimization_validator import validate_recommendations_batch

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


def _sample_profile() -> CandidateProfileData:
    return CandidateProfileData(
        professional_summary="Backend engineer building Python services.",
        technical_skills=[
            TechnicalSkill(
                name="Python",
                origin="ai_extracted",
                evidence_references=[EvidenceReference(source_excerpt="Python")],
            ),
            TechnicalSkill(
                name="FastAPI",
                origin="user_added",
                evidence_references=[EvidenceReference(source_excerpt="FastAPI")],
            ),
            TechnicalSkill(
                name="React",
                origin="ai_extracted",
                evidence_references=[EvidenceReference(source_excerpt="React")],
            ),
        ],
        education=[
            EducationEntry(
                institution="State University",
                degree="B.S. Computer Science",
                start_date="2019",
                end_date="2023",
            )
        ],
        work_experience=[
            ExperienceEntry(
                organization="Acme Corp",
                job_title="Software Engineer",
                start_date="2023-06",
                end_date="Present",
                responsibilities=["Built REST APIs with FastAPI and PostgreSQL."],
                technologies=["Python", "FastAPI", "PostgreSQL"],
            )
        ],
    )


def _sample_sections() -> list[DetectedSection]:
    return [
        DetectedSection(
            section_type="contact_information",
            heading="Contact",
            content="Jordan Candidate\njordan@example.com\n+1-555-0199\nhttps://github.com/jordan",
            char_start=0,
            char_end=70,
            confidence=0.95,
        ),
        DetectedSection(
            section_type="interests",
            heading="Interests",
            content="Open-source tooling",
            char_start=71,
            char_end=100,
            confidence=0.8,
        ),
    ]


def test_baseline_document_builder_and_ai_sanitization() -> None:
    doc = build_baseline_document(
        detected_sections=_sample_sections(),
        profile=_sample_profile(),
    )
    assert doc.contact_information.full_name == "Jordan Candidate"
    assert doc.contact_information.email == "jordan@example.com"
    assert doc.technical_skills[0].id == "skill-1"
    assert doc.technical_skills[1].origin == "user_added"
    assert len(doc.additional_sections) == 1
    assert doc.additional_sections[0].origin == "original_resume"

    sanitized = sanitize_document_for_ai(doc)
    assert "contact_information" not in sanitized
    assert "jordan@example.com" not in str(sanitized)


def test_validator_rejects_hallucinated_metrics_skills_and_leadership() -> None:
    profile = _sample_profile()
    baseline = build_baseline_document(detected_sections=_sample_sections(), profile=profile)
    norm_text = (
        "Jordan Candidate Software Engineer at Acme Corp "
        "Built REST APIs with FastAPI and PostgreSQL. Python FastAPI React."
    )
    req_ids = {"req-1", "req-2"}

    drafts = [
        # 1. Hallucinated metric (45% and 50000 users)
        OptimizationRecommendationDraft(
            category="experience_rewrite",
            priority="high",
            target_section_id="work_experience",
            target_entry_id="exp-1",
            operation_type="replace_text",
            original_content="Built REST APIs with FastAPI and PostgreSQL.",
            suggested_content=(
                "Built REST APIs with FastAPI, improving latency by 45% for 50000 users."
            ),
            rationale="Quantifies impact.",
            candidate_evidence_references=[
                OptimizationEvidenceRef(
                    source_section_id="work_experience",
                    source_entry_id="exp-1",
                    source_excerpt="Built REST APIs with FastAPI and PostgreSQL.",
                )
            ],
            job_requirement_references=["req-1"],
        ),
        # 2. Hallucinated technology (Kubernetes) + React Native when only React exists
        OptimizationRecommendationDraft(
            category="skills_organization",
            priority="high",
            target_section_id="technical_skills",
            operation_type="add_supported_entry",
            suggested_content="Kubernetes, React Native",
            rationale="Matches job.",
            candidate_evidence_references=[OptimizationEvidenceRef(source_excerpt="React")],
            job_requirement_references=["req-2"],
        ),
        # 3. Unsupported leadership claim
        OptimizationRecommendationDraft(
            category="experience_rewrite",
            priority="medium",
            target_section_id="work_experience",
            target_entry_id="exp-1",
            operation_type="replace_text",
            original_content="Built REST APIs with FastAPI and PostgreSQL.",
            suggested_content="Led a team to build REST APIs with FastAPI and PostgreSQL.",
            rationale="Highlights leadership.",
            candidate_evidence_references=[
                OptimizationEvidenceRef(
                    source_excerpt="Built REST APIs with FastAPI and PostgreSQL."
                )
            ],
            job_requirement_references=["req-1"],
        ),
        # 4. Valid grounded improvement
        OptimizationRecommendationDraft(
            category="experience_rewrite",
            priority="high",
            target_section_id="work_experience",
            target_entry_id="exp-1",
            operation_type="replace_text",
            original_content="Built REST APIs with FastAPI and PostgreSQL.",
            suggested_content=(
                "Designed and implemented REST APIs using Python, FastAPI, and PostgreSQL."
            ),
            rationale="Highlights Python and REST API terminology.",
            candidate_evidence_references=[
                OptimizationEvidenceRef(
                    source_excerpt="Built REST APIs with FastAPI and PostgreSQL."
                )
            ],
            job_requirement_references=["req-1", "req-nonexistent"],
        ),
        # 5. Advisory skill development
        OptimizationRecommendationDraft(
            category="skill_development",
            priority="medium",
            target_section_id="technical_skills",
            operation_type="advisory_only",
            suggested_content="Consider learning Docker to align with deployment requirements.",
            rationale="Docker is not evidenced in your profile.",
            job_requirement_references=["req-2"],
        ),
    ]

    validated = validate_recommendations_batch(
        drafts=drafts,
        baseline_document=baseline,
        profile=profile,
        normalized_resume_text=norm_text,
        requirement_ids=req_ids,
    )

    assert validated[0].validation_status == "rejected_unsupported"
    assert any("numeric" in w.lower() for w in validated[0].validation_warnings)

    assert validated[1].validation_status == "rejected_unsupported"
    assert any("technologies" in w.lower() for w in validated[1].validation_warnings)

    assert validated[2].validation_status == "needs_clarification"
    assert any("led a team" in w.lower() for w in validated[2].validation_warnings)

    assert validated[3].validation_status == "valid"
    assert validated[3].valid_requirement_ids == ["req-1"]
    assert any("req-nonexistent" in w for w in validated[3].validation_warnings)

    assert validated[4].validation_status == "valid"


def test_deterministic_document_transformer_accept_reset_and_safety() -> None:
    baseline = build_baseline_document(
        detected_sections=_sample_sections(),
        profile=_sample_profile(),
    )
    rec_valid = SimpleNamespace(
        id=uuid4(),
        category="experience_rewrite",
        target_section_id="work_experience",
        target_entry_id="exp-1",
        operation_type="replace_text",
        original_content="Built REST APIs with FastAPI and PostgreSQL.",
        suggested_content=(
            "Designed and implemented REST APIs using Python, FastAPI, and PostgreSQL."
        ),
        user_edited_content=None,
        validation_status="valid",
        review_status="accepted",
    )
    rec_rejected = SimpleNamespace(
        id=uuid4(),
        category="skills_organization",
        target_section_id="technical_skills",
        target_entry_id=None,
        operation_type="add_supported_entry",
        original_content=None,
        suggested_content="Kubernetes",
        user_edited_content=None,
        validation_status="rejected_unsupported",
        review_status="accepted",  # Even if flagged accepted, transformer blocks it
    )

    updated, warnings = apply_accepted_recommendations(
        baseline=baseline,
        recommendations=[rec_valid, rec_rejected],
    )
    assert updated.work_experience[0].responsibilities[0] == (
        "Designed and implemented REST APIs using Python, FastAPI, and PostgreSQL."
    )
    assert updated.work_experience[0].origin == "optimization_accepted"
    assert all(s.name != "Kubernetes" for s in updated.technical_skills)
    assert any("rejected_unsupported" in w for w in warnings)

    # Resetting restores baseline cleanly
    rec_valid.review_status = "pending"
    restored, _ = apply_accepted_recommendations(
        baseline=baseline,
        recommendations=[rec_valid],
    )
    assert restored.model_dump() == baseline.model_dump()
    assert "Designed and implemented REST APIs" in render_document_to_text(updated)


def test_optimization_endpoints_lifecycle_and_ownership(monkeypatch) -> None:
    now = datetime.now(UTC)
    analysis_id = uuid4()
    resume_id = uuid4()
    profile_id = uuid4()
    target_job_id = uuid4()
    job_req_id = uuid4()

    profile_data = _sample_profile()
    requirements_data = JobRequirementsData(
        job_title="Backend Engineer",
        required_technical_skills=[
            ExtractedRequirement(
                id="req-1",
                description="Python and FastAPI",
                category="technical_skill",
                priority="required",
                evidence=[JobEvidenceReference(source_excerpt="Python and FastAPI")],
            ),
            ExtractedRequirement(
                id="req-2",
                description="PostgreSQL",
                category="technical_skill",
                priority="required",
                evidence=[JobEvidenceReference(source_excerpt="PostgreSQL")],
            ),
        ],
        relevant_keywords=["Python", "FastAPI", "PostgreSQL", "REST APIs"],
    )

    state: dict = {
        "sessions": {},
        "recs": {},
        "versions": {},
    }

    fake_resume = SimpleNamespace(
        id=resume_id,
        user_id=USER_A,
        display_name="Jordan Resume",
        checksum="abc123",
    )
    fake_extraction = SimpleNamespace(
        resume_id=resume_id,
        user_id=USER_A,
        normalized_text=(
            "Jordan Candidate Software Engineer at Acme Corp "
            "Built REST APIs with FastAPI and PostgreSQL."
        ),
        detected_sections=[s.model_dump(mode="json") for s in _sample_sections()],
        extraction_metadata={"page_count": 1, "word_count": 120},
        warnings=[],
    )
    fake_profile = SimpleNamespace(
        id=profile_id,
        user_id=USER_A,
        resume_id=resume_id,
        updated_at=now,
    )
    fake_target_job = SimpleNamespace(
        id=target_job_id,
        user_id=USER_A,
        role_title="Backend Engineer",
        company_name="Example Co",
    )
    fake_job_req = SimpleNamespace(
        id=job_req_id,
        requirements_data=requirements_data.model_dump(mode="json"),
    )
    fake_analysis = SimpleNamespace(
        id=analysis_id,
        user_id=USER_A,
        resume_id=resume_id,
        target_job_id=target_job_id,
        candidate_profile_snapshot=profile_data.model_dump(mode="json"),
        overall_score=78.5,
        scoring_version="rolefit_score_v1",
        component_scores={
            "skills": 80.0,
            "experience": 75.0,
            "keywords": 70.0,
            "ats_readability": 90.0,
        },
        effective_weights={
            "skills": 0.4,
            "experience": 0.25,
            "keywords": 0.2,
            "ats_readability": 0.15,
        },
        gap_analysis={
            "matched": [{"requirement_id": "req-1"}],
            "partial_match": [],
            "underrepresented": [],
            "not_evidenced": [{"requirement_id": "req-2"}],
        },
        assessment_coverage={
            "component_details": {"keywords": {"supported_but_absent": ["PostgreSQL"]}}
        },
        created_at=now,
    )

    class FakeSession:
        def commit(self) -> None:
            pass

        def refresh(self, _obj) -> None:
            pass

    fake_db = FakeSession()

    # Patch repository functions used by optimization_service
    from app.repositories import analyses as analysis_repo
    from app.repositories import candidate_profiles as cp_repo
    from app.repositories import optimizations as opt_repo
    from app.repositories import resumes as resume_repo

    monkeypatch.setattr(
        analysis_repo,
        "get_analysis_bundle",
        lambda _s, uid, aid: (
            (fake_analysis, fake_target_job, fake_job_req, fake_resume)
            if uid == USER_A and aid == analysis_id
            else None
        ),
    )
    monkeypatch.setattr(
        resume_repo,
        "get_extraction_for_user",
        lambda _s, uid, rid: (
            (fake_resume, fake_extraction) if uid == USER_A and rid == resume_id else None
        ),
    )
    monkeypatch.setattr(
        cp_repo,
        "get_candidate_profile_by_resume",
        lambda _s, uid, rid: fake_profile if uid == USER_A and rid == resume_id else None,
    )
    monkeypatch.setattr(cp_repo, "record_ai_usage_log", lambda *_args, **_kwargs: None)

    def fake_create_opt_session(_s, **kwargs):
        sid = uuid4()
        recs_payloads = kwargs.pop("recommendations_payloads")
        opt_sess = SimpleNamespace(
            id=sid,
            comparison_score_snapshot=None,
            review_status="in_review",
            revision=1,
            created_at=now,
            updated_at=now,
            **kwargs,
        )
        state["sessions"][sid] = opt_sess
        recs = []
        for item in recs_payloads:
            rid = uuid4()
            rec = SimpleNamespace(
                id=rid,
                user_id=kwargs["user_id"],
                optimization_session_id=sid,
                user_edited_content=None,
                created_at=now,
                updated_at=now,
                **item,
            )
            recs.append(rec)
        state["recs"][sid] = recs
        return opt_sess, recs

    monkeypatch.setattr(opt_repo, "create_optimization_session", fake_create_opt_session)
    monkeypatch.setattr(
        opt_repo,
        "get_optimization_session_for_user",
        lambda _s, uid, oid: (
            (
                state["sessions"][oid],
                state["recs"][oid],
                fake_analysis,
                fake_target_job,
                fake_resume,
            )
            if oid in state["sessions"] and state["sessions"][oid].user_id == uid
            else None
        ),
    )
    monkeypatch.setattr(
        opt_repo,
        "list_optimization_sessions_for_user",
        lambda _s, uid, limit=20, offset=0: (
            [
                (
                    s,
                    fake_target_job,
                    fake_resume,
                    len(state["recs"][s.id]),
                    sum(
                        1 for r in state["recs"][s.id] if r.review_status in ("accepted", "edited")
                    ),
                )
                for s in state["sessions"].values()
                if s.user_id == uid
            ],
            sum(1 for s in state["sessions"].values() if s.user_id == uid),
        ),
    )
    monkeypatch.setattr(
        opt_repo,
        "next_resume_version_number",
        lambda _s, uid, rid: (
            sum(1 for v in state["versions"].values() if v.user_id == uid and v.resume_id == rid)
            + 1
        ),
    )

    def fake_create_version(_s, **kwargs):
        vid = uuid4()
        ver = SimpleNamespace(id=vid, created_at=now, updated_at=now, **kwargs)
        state["versions"][vid] = ver
        return ver

    monkeypatch.setattr(opt_repo, "create_resume_version", fake_create_version)
    monkeypatch.setattr(
        opt_repo,
        "list_resume_versions_for_user",
        lambda _s, uid, limit=20, offset=0: (
            [
                (v, fake_resume, fake_target_job)
                for v in state["versions"].values()
                if v.user_id == uid
            ],
            sum(1 for v in state["versions"].values() if v.user_id == uid),
        ),
    )
    monkeypatch.setattr(
        opt_repo,
        "get_resume_version_for_user",
        lambda _s, uid, vid: (
            (state["versions"][vid], fake_resume, fake_target_job)
            if vid in state["versions"] and state["versions"][vid].user_id == uid
            else None
        ),
    )

    def fake_delete_version(_s, uid, vid):
        if vid in state["versions"] and state["versions"][vid].user_id == uid:
            del state["versions"][vid]
            return True
        return False

    monkeypatch.setattr(opt_repo, "delete_resume_version_for_user", fake_delete_version)

    # Mock AIService
    batch = OptimizationGenerationBatch(
        recommendations=[
            OptimizationRecommendationDraft(
                category="experience_rewrite",
                priority="high",
                target_section_id="work_experience",
                target_entry_id="exp-1",
                operation_type="replace_text",
                original_content="Built REST APIs with FastAPI and PostgreSQL.",
                suggested_content="Engineered REST APIs using Python, FastAPI, and PostgreSQL.",
                rationale="Surfaces Python alongside FastAPI and PostgreSQL.",
                candidate_evidence_references=[
                    OptimizationEvidenceRef(
                        source_excerpt="Built REST APIs with FastAPI and PostgreSQL."
                    )
                ],
                job_requirement_references=["req-1", "req-2"],
            ),
            OptimizationRecommendationDraft(
                category="skill_development",
                priority="low",
                target_section_id="technical_skills",
                operation_type="advisory_only",
                suggested_content="Consider learning Docker.",
                rationale="Advisory item.",
                job_requirement_references=["req-2"],
            ),
        ]
    )
    monkeypatch.setattr(
        optimization_service.AIService,
        "generate_structured",
        lambda _self, _req, allow_fallback=False: SimpleNamespace(
            result=StructuredGenerationResult(
                provider="groq",
                model="openai/gpt-oss-120b",
                parsed=batch,
                usage=AIUsageMetadata(
                    input_tokens=400,
                    output_tokens=200,
                    latency_ms=800,
                ),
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
        f"/api/v1/analyses/{analysis_id}/optimizations",
        json={"consent_external_ai": False},
    )
    assert res.status_code == 400

    # 2. Generate optimization session
    res = client.post(
        f"/api/v1/analyses/{analysis_id}/optimizations",
        json={"consent_external_ai": True},
    )
    assert res.status_code == 201
    opt_data = res.json()
    opt_id = opt_data["id"]
    assert opt_data["revision"] == 1
    assert len(opt_data["recommendations"]) == 2
    rec_edit_id = opt_data["recommendations"][0]["id"]
    rec_adv_id = opt_data["recommendations"][1]["id"]

    # 3. Advisory cannot be accepted
    res = client.patch(
        f"/api/v1/optimizations/{opt_id}/recommendations/{rec_adv_id}",
        json={"action": "accept", "expected_revision": 1},
    )
    assert res.status_code == 422

    # 4. Accept recommendation -> updates current_document & bumps revision
    res = client.patch(
        f"/api/v1/optimizations/{opt_id}/recommendations/{rec_edit_id}",
        json={"action": "accept", "expected_revision": 1},
    )
    assert res.status_code == 200
    assert res.json()["revision"] == 2
    assert (
        res.json()["current_document"]["work_experience"][0]["responsibilities"][0]
        == "Engineered REST APIs using Python, FastAPI, and PostgreSQL."
    )

    # 5. Stale revision returns 409
    res = client.patch(
        f"/api/v1/optimizations/{opt_id}/recommendations/{rec_edit_id}",
        json={"action": "reset", "expected_revision": 1},
    )
    assert res.status_code == 409

    # 6. Compare scores
    res = client.post(f"/api/v1/optimizations/{opt_id}/compare")
    assert res.status_code == 200
    comp = res.json()
    assert comp["draft"]["ats_is_provisional"] is True
    assert comp["baseline"]["overall_rolefit_score"] == 78.5

    # 7. Save version & list/get
    res = client.post(
        f"/api/v1/optimizations/{opt_id}/save-version",
        json={"version_name": "Backend Engineer v1", "expected_revision": 2},
    )
    assert res.status_code == 201
    ver_id = res.json()["id"]
    assert res.json()["version_number"] == 1

    assert client.get("/api/v1/resume-versions").json()["total"] == 1
    assert client.get(f"/api/v1/resume-versions/{ver_id}").status_code == 200

    # 8. Cross-account denial (USER_B)
    active_user["user"] = AuthenticatedUser(id=USER_B, email="b@example.com", initial_name="User B")
    assert client.get(f"/api/v1/optimizations/{opt_id}").status_code == 404
    assert client.get(f"/api/v1/resume-versions/{ver_id}").status_code == 404
    assert client.delete(f"/api/v1/resume-versions/{ver_id}").status_code == 404

    # 9. USER_A can delete saved version
    active_user["user"] = AuthenticatedUser(id=USER_A, email="a@example.com", initial_name="User A")
    assert client.delete(f"/api/v1/resume-versions/{ver_id}").status_code == 204
    assert client.get("/api/v1/resume-versions").json()["total"] == 0
