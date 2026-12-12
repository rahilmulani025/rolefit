from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.ai.jd_grounding import validate_and_ground_job_requirements
from app.ai.providers.base import AIUsageMetadata, StructuredGenerationResult
from app.ai.schemas.candidate_profile import (
    CandidateProfileData,
    ExperienceEntry,
    ProjectEntry,
    TechnicalSkill,
)
from app.ai.schemas.job_analysis import (
    ExtractedRequirement,
    JobEvidenceReference,
    JobRequirementsData,
    SemanticMatchBatch,
    SemanticMatchDecision,
)
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings
from app.main import create_app
from app.services import analysis_service
from app.services.matching_engine import run_hybrid_matching
from app.services.scoring_engine import (
    calculate_non_overlapping_experience_months,
    compute_rolefit_score,
    interpret_score,
)
from app.services.skill_normalizer import are_skills_equivalent, is_protected_distinct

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


def test_skill_normalization_and_distinctions() -> None:
    assert are_skills_equivalent("JavaScript", "JS") is True
    assert are_skills_equivalent("TypeScript", "TS") is True
    assert are_skills_equivalent("PostgreSQL", "Postgres") is True
    assert are_skills_equivalent("Amazon Web Services", "AWS") is True
    assert are_skills_equivalent("Continuous Integration", "CI") is True

    assert is_protected_distinct("Java", "JavaScript") is True
    assert is_protected_distinct("C", "C++") is True
    assert is_protected_distinct("C#", "C++") is True
    assert is_protected_distinct("SQL", "NoSQL") is True
    assert is_protected_distinct("React", "React Native") is True
    assert are_skills_equivalent("Java", "JavaScript") is False
    assert are_skills_equivalent("React", "React Native") is False


def test_jd_grounding_removes_hallucinations_and_inferred_years() -> None:
    jd_text = "We need a Junior Backend Developer with Python and PostgreSQL or MySQL."
    raw = JobRequirementsData(
        minimum_experience_years=3.0,  # Not in JD!
        required_technical_skills=[
            ExtractedRequirement(
                description="Python",
                evidence=[JobEvidenceReference(source_excerpt="Python")],
            ),
            ExtractedRequirement(
                description="PostgreSQL",
                alternatives=["MySQL"],
                evidence=[JobEvidenceReference(source_excerpt="PostgreSQL or MySQL")],
            ),
            ExtractedRequirement(
                description="Kubernetes",  # Hallucinated!
                evidence=[JobEvidenceReference(source_excerpt="5 years Kubernetes")],
            ),
        ],
    )
    grounded = validate_and_ground_job_requirements(raw, jd_text)
    assert grounded.minimum_experience_years is None
    assert [r.description for r in grounded.required_technical_skills] == ["Python", "PostgreSQL"]
    assert grounded.required_technical_skills[1].alternatives == ["MySQL"]
    assert any("Removed ungrounded" in w for w in grounded.warnings)


def test_experience_duration_overlapping_and_projects_excluded() -> None:
    work = [
        ExperienceEntry(
            organization="Org A",
            job_title="Dev",
            start_date="2024-01",
            end_date="2024-12",  # 12 months
        ),
        ExperienceEntry(
            organization="Org B",
            job_title="Part-time Dev",
            start_date="2024-07",
            end_date="2025-06",  # 12 months, overlaps 6 months -> union is 18 months!
        ),
    ]
    months, ambiguous = calculate_non_overlapping_experience_months(work, [])
    assert months == 18
    assert ambiguous is False

    # Ambiguous date flagged
    months_amb, amb_flag = calculate_non_overlapping_experience_months(
        [ExperienceEntry(organization="Org C", job_title="Intern", start_date=None, end_date=None)],
        [],
    )
    assert months_amb is None
    assert amb_flag is True


def test_hand_calculated_deterministic_scoring_and_weight_normalization() -> None:
    profile = CandidateProfileData(
        technical_skills=[
            TechnicalSkill(name="Python"),
            TechnicalSkill(name="Postgres"),
        ],
        projects=[ProjectEntry(title="RoleFit Demo", technologies=["Python"])],
    )
    reqs = JobRequirementsData(
        required_technical_skills=[
            ExtractedRequirement(id="req_tech_1", description="Python", priority="required"),
            ExtractedRequirement(id="req_tech_2", description="PostgreSQL", priority="required"),
            ExtractedRequirement(id="req_tech_3", description="Docker", priority="required"),
        ],
        preferred_technical_skills=[
            ExtractedRequirement(id="pref_tech_1", description="Redis", priority="preferred"),
        ],
        relevant_keywords=["Python", "PostgreSQL", "Postgres", "Docker"],  # Postgres deduplicated!
    )
    normalized_resume = "Skills\nPython, PostgreSQL\nProjects\nRoleFit Demo"
    matches, _, _ = run_hybrid_matching(
        profile=profile,
        normalized_resume_text=normalized_resume,
        requirements=reqs,
        settings=_test_settings(),
        use_ai_semantic=False,
    )

    # Hand-calculated Skills Score:
    # req_tech_1 (Python, w=2, matched=1.0) = 2.0
    # req_tech_2 (PostgreSQL, w=2, matched via alias=1.0) = 2.0
    # req_tech_3 (Docker, w=2, not_evidenced=0.0) = 0.0
    # pref_tech_1 (Redis, w=1, not_evidenced=0.0) = 0.0
    # Total weight = 7.0, weighted sum = 4.0 -> 4/7 * 100 = 57.14
    #
    # Hand-calculated Experience Score (fresher role, no min years, has project): 100.0
    # Hand-calculated Keyword Score: unique canonical keywords = [Python, PostgreSQL, Docker] (3).
    #   Present in resume = [Python, PostgreSQL] (2) -> 2/3 * 100 = 66.67
    # Hand-calculated ATS Readability:
    #   text < 150 chars (15) + 2 sections (15) + core section (20) + 0 warnings (15) = 65.0
    #
    # Overall: 0.40 * 57.14 + 0.25 * 100.0 + 0.20 * 66.67 + 0.15 * 65.0
    #   = 22.856 + 25.0 + 13.334 + 9.75 = 70.94
    score_bundle = compute_rolefit_score(
        profile=profile,
        requirements=reqs,
        matches=matches,
        normalized_resume_text=normalized_resume,
        detected_sections=[
            {"section_type": "technical_skills"},
            {"section_type": "projects"},
        ],
        extraction_metadata={"is_image_only": False, "char_count": len(normalized_resume)},
        extraction_warnings=[],
    )
    assert score_bundle["component_scores"]["skills"] == 57.14
    assert score_bundle["component_scores"]["experience"] == 100.0
    assert score_bundle["component_scores"]["keywords"] == 66.67
    assert score_bundle["component_scores"]["ats_readability"] == 65.0
    assert score_bundle["overall_score"] == 70.94
    assert score_bundle["interpretation"] == "good_alignment"

    # Reproducibility check
    score_bundle_2 = compute_rolefit_score(
        profile=profile,
        requirements=reqs,
        matches=matches,
        normalized_resume_text=normalized_resume,
        detected_sections=[
            {"section_type": "technical_skills"},
            {"section_type": "projects"},
        ],
        extraction_metadata={"is_image_only": False, "char_count": len(normalized_resume)},
        extraction_warnings=[],
    )
    assert score_bundle == score_bundle_2

    # Score boundary checks
    assert interpret_score(85.0) == "strong_alignment"
    assert interpret_score(70.0) == "good_alignment"
    assert interpret_score(50.0) == "moderate_alignment"
    assert interpret_score(49.99) == "limited_alignment"
    assert interpret_score(None) == "insufficient_evidence"


def test_semantic_matching_rejects_unverified_excerpts(monkeypatch) -> None:
    profile = CandidateProfileData(technical_skills=[TechnicalSkill(name="Python")])
    reqs = JobRequirementsData(
        required_technical_skills=[
            ExtractedRequirement(
                id="req_tech_1", description="Distributed systems", priority="required"
            ),
        ]
    )

    def fake_ai(_self, _req, allow_fallback=False):
        _ = allow_fallback
        return SimpleNamespace(
            result=StructuredGenerationResult(
                provider="groq",
                model="openai/gpt-oss-120b",
                parsed=SemanticMatchBatch(
                    decisions=[
                        SemanticMatchDecision(
                            requirement_id="req_tech_1",
                            classification="matched",
                            explanation="Claimed distributed systems",
                            evidence_excerpts=["Invented quote not in resume"],
                        )
                    ]
                ),
                usage=AIUsageMetadata(50, 20, 100),
            ),
            retry_count=0,
            used_fallback=False,
        )

    monkeypatch.setattr("app.services.matching_engine.AIService.generate_structured", fake_ai)
    matches, _, _ = run_hybrid_matching(
        profile=profile,
        normalized_resume_text="Python developer",
        requirements=reqs,
        settings=_test_settings(),
        use_ai_semantic=True,
    )
    assert matches[0].classification == "not_evidenced"
    assert matches[0].review_warning is not None


def test_analysis_api_lifecycle_snapshots_and_ownership(monkeypatch) -> None:
    settings = _test_settings()
    app = create_app(settings)
    current_user = {"user": AuthenticatedUser(USER_A, "a@example.test", "User A")}
    app.app.dependency_overrides[require_user] = lambda: current_user["user"]
    app.app.dependency_overrides[get_db] = lambda: object()

    resume_id = uuid4()
    cp_id = uuid4()
    resumes = {
        resume_id: SimpleNamespace(
            id=resume_id,
            user_id=USER_A,
            display_name="Taylor Resume",
            checksum="chk-res-1",
            processing_status="completed",
        )
    }
    extractions = {
        resume_id: SimpleNamespace(
            resume_id=resume_id,
            normalized_text="Skills\nPython, FastAPI\nProjects\nAPI Demo",
            detected_sections=[
                {"section_type": "technical_skills"},
                {"section_type": "projects"},
            ],
            extraction_metadata={"is_image_only": False, "char_count": 40},
            warnings=[],
        )
    }
    profiles = {
        resume_id: SimpleNamespace(
            id=cp_id,
            user_id=USER_A,
            resume_id=resume_id,
            review_status="confirmed",
            profile_data=CandidateProfileData(
                technical_skills=[TechnicalSkill(name="Python"), TechnicalSkill(name="FastAPI")]
            ).model_dump(mode="json"),
        )
    }
    target_jobs: dict[UUID, SimpleNamespace] = {}
    job_reqs: dict[UUID, SimpleNamespace] = {}
    analyses: dict[UUID, SimpleNamespace] = {}

    class FakeSession:
        def execute(self, *_args, **_kwargs):
            return None

    class FakeFactory:
        @contextmanager
        def begin(self):
            yield FakeSession()

    app.app.state.database_sessions = FakeFactory()

    monkeypatch.setattr(
        analysis_service.resume_repo,
        "get_extraction_for_user",
        lambda _s, uid, rid: (
            (resumes[rid], extractions[rid])
            if rid in resumes and resumes[rid].user_id == uid
            else None
        ),
    )
    monkeypatch.setattr(
        analysis_service.cp_repo,
        "get_candidate_profile_by_resume",
        lambda _s, uid, rid: (
            profiles[rid] if rid in profiles and profiles[rid].user_id == uid else None
        ),
    )
    monkeypatch.setattr(analysis_service.cp_repo, "record_ai_usage_log", lambda _s, **_kw: None)

    def get_or_create_job(
        _s, *, user_id, role_title, company_name, location, job_description, description_checksum
    ):
        for j in target_jobs.values():
            if (
                j.user_id == user_id
                and j.description_checksum == description_checksum
                and j.role_title == role_title
            ):
                return j
        j = SimpleNamespace(
            id=uuid4(),
            user_id=user_id,
            role_title=role_title,
            company_name=company_name,
            location=location,
            job_description=job_description,
            description_checksum=description_checksum,
        )
        target_jobs[j.id] = j
        return j

    def get_cached_req(_s, **_kw):
        return None

    def create_req(
        _s,
        *,
        user_id,
        target_job_id,
        schema_version,
        requirements_data,
        provider,
        model,
        prompt_version,
        source_checksum,
        warnings,
    ):
        r = SimpleNamespace(
            id=uuid4(),
            user_id=user_id,
            target_job_id=target_job_id,
            requirements_data=requirements_data,
        )
        job_reqs[r.id] = r
        return r

    def get_cached_analysis(_s, *, user_id, source_fingerprint):
        for a in analyses.values():
            if a.user_id == user_id and a.source_fingerprint == source_fingerprint:
                return a
        return None

    def create_analysis(_s, **kw):
        now = datetime.now(UTC)
        a = SimpleNamespace(id=uuid4(), created_at=now, updated_at=now, **kw)
        analyses[a.id] = a
        return a

    def get_bundle(_s, uid, aid):
        a = analyses.get(aid)
        if not a or a.user_id != uid:
            return None
        return (
            a,
            target_jobs[a.target_job_id],
            job_reqs[a.job_requirements_id],
            resumes[a.resume_id],
        )

    def list_analyses_fn(_s, uid, *, limit=20, offset=0):
        rows = [
            (a, target_jobs[a.target_job_id], resumes[a.resume_id])
            for a in analyses.values()
            if a.user_id == uid
        ]
        return rows[offset : offset + limit], len(rows)

    def delete_analysis_fn(_s, uid, aid):
        a = analyses.get(aid)
        if not a or a.user_id != uid:
            return False
        analyses.pop(aid, None)
        return True

    monkeypatch.setattr(
        analysis_service.analysis_repo, "get_or_create_target_job", get_or_create_job
    )
    monkeypatch.setattr(
        analysis_service.analysis_repo, "get_cached_job_requirements", get_cached_req
    )
    monkeypatch.setattr(analysis_service.analysis_repo, "create_job_requirements", create_req)
    monkeypatch.setattr(analysis_service.analysis_repo, "get_cached_analysis", get_cached_analysis)
    monkeypatch.setattr(analysis_service.analysis_repo, "create_analysis", create_analysis)
    monkeypatch.setattr(analysis_service.analysis_repo, "get_analysis_bundle", get_bundle)

    from app.api.v1 import analyses as analyses_api

    monkeypatch.setattr(analyses_api.analysis_repo, "list_analyses", list_analyses_fn)
    monkeypatch.setattr(analyses_api.analysis_repo, "get_analysis_bundle", get_bundle)
    monkeypatch.setattr(analyses_api.analysis_repo, "delete_analysis", delete_analysis_fn)

    ai_calls = {"count": 0}

    def fake_jd_ai(_self, _req, allow_fallback=False):
        _ = allow_fallback
        ai_calls["count"] += 1
        return SimpleNamespace(
            result=StructuredGenerationResult(
                provider="groq",
                model="openai/gpt-oss-120b",
                parsed=JobRequirementsData(
                    required_technical_skills=[
                        ExtractedRequirement(
                            description="Python",
                            evidence=[JobEvidenceReference(source_excerpt="Python")],
                        )
                    ],
                    relevant_keywords=["Python"],
                ),
                usage=AIUsageMetadata(80, 40, 120),
            ),
            retry_count=0,
            used_fallback=False,
        )

    monkeypatch.setattr(analysis_service.AIService, "generate_structured", fake_jd_ai)

    client = TestClient(app)
    jd_text = "We are hiring a Junior Python Developer with experience building Python APIs."

    # Consent required
    no_consent = client.post(
        "/api/v1/analyses",
        json={
            "resume_id": str(resume_id),
            "role_title": "Junior Python Dev",
            "job_description": jd_text,
            "consent_external_ai": False,
        },
    )
    assert no_consent.status_code == 422

    # Unconfirmed profile rejected
    profiles[resume_id].review_status = "needs_review"
    unconf = client.post(
        "/api/v1/analyses",
        json={
            "resume_id": str(resume_id),
            "role_title": "Junior Python Dev",
            "job_description": jd_text,
            "consent_external_ai": True,
        },
    )
    assert unconf.status_code == 422
    assert unconf.json()["error"]["code"] == "candidate_profile_not_confirmed"

    # Confirmed profile succeeds
    profiles[resume_id].review_status = "confirmed"
    created = client.post(
        "/api/v1/analyses",
        json={
            "resume_id": str(resume_id),
            "role_title": "Junior Python Dev",
            "job_description": jd_text,
            "consent_external_ai": True,
        },
    )
    assert created.status_code == 201
    aid = created.json()["id"]
    assert created.json()["overall_score"] is not None
    assert ai_calls["count"] == 1

    # Duplicate call returns cached analysis without extra AI call
    dup = client.post(
        "/api/v1/analyses",
        json={
            "resume_id": str(resume_id),
            "role_title": "Junior Python Dev",
            "job_description": jd_text,
            "consent_external_ai": True,
        },
    )
    assert dup.status_code == 200 or dup.status_code == 201
    assert dup.json()["id"] == aid
    assert ai_calls["count"] == 1

    # Cross-account isolation (User B)
    current_user["user"] = AuthenticatedUser(USER_B, "b@example.test", "User B")
    assert client.get(f"/api/v1/analyses/{aid}").status_code == 404
    assert client.delete(f"/api/v1/analyses/{aid}").status_code == 404
    assert client.get("/api/v1/analyses").json()["total"] == 0

    # User A deletes cleanly
    current_user["user"] = AuthenticatedUser(USER_A, "a@example.test", "User A")
    assert client.delete(f"/api/v1/analyses/{aid}").status_code == 200
