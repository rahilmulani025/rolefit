import json
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import groq
import httpx
import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors

from app.ai.exceptions import AIProviderError
from app.ai.grounding import validate_and_ground_profile
from app.ai.privacy import prepare_resume_for_ai
from app.ai.prompts.candidate_profile_extraction_v1 import PROMPT_VERSION
from app.ai.providers.base import (
    AIUsageMetadata,
    StructuredGenerationRequest,
    StructuredGenerationResult,
)
from app.ai.providers.factory import create_provider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.groq_provider import GroqProvider
from app.ai.schemas.candidate_profile import (
    CANDIDATE_PROFILE_SCHEMA_VERSION,
    CandidateProfileData,
    EvidenceReference,
    ExperienceEntry,
    TechnicalSkill,
)
from app.ai.service import AIService
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings
from app.main import create_app
from app.schemas.resume import DetectedSection
from app.services import candidate_profile_service as cp_service

USER_A = UUID("d9b60b49-91da-46c0-b323-7c765c8d342a")
USER_B = UUID("66f9e860-1074-4982-aa73-d891fdb98136")


def _base_settings(**overrides) -> Settings:
    defaults = {
        "_env_file": None,
        "app_env": "test",
        "database_url": None,
        "supabase_url": "https://example.supabase.co",
        "supabase_publishable_key": "sb_publishable_test_key",
        "cors_allowed_origins": ["http://localhost:3000"],
        "ai_provider": "groq",
        "ai_fallback_provider": "gemini",
        "ai_fallback_enabled": False,
        "groq_api_key": None,
        "gemini_api_key": None,
        "ai_max_retries": 1,
        "ai_timeout_seconds": 30,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _sample_profile_json() -> str:
    data = CandidateProfileData(
        professional_summary="Backend developer experienced in Python and FastAPI.",
        technical_skills=[
            TechnicalSkill(
                name="Python",
                category="Languages",
                evidence_references=[
                    EvidenceReference(
                        source_section_id="section_1",
                        source_page=1,
                        source_excerpt="Python, FastAPI, PostgreSQL",
                    )
                ],
            )
        ],
        work_experience=[
            ExperienceEntry(
                organization="Example Lab",
                job_title="Backend Intern",
                responsibilities=["Built FastAPI endpoints"],
                technologies=["Python", "FastAPI"],
                evidence_references=[
                    EvidenceReference(
                        source_section_id="section_2",
                        source_page=1,
                        source_excerpt="Backend Intern at Example Lab",
                    )
                ],
            )
        ],
    )
    return data.model_dump_json()


def test_provider_factory_and_missing_config() -> None:
    s_empty = _base_settings()
    with pytest.raises(AIProviderError) as exc:
        create_provider("groq", s_empty)
    assert exc.value.code == "ai_not_configured"

    with pytest.raises(AIProviderError) as exc2:
        create_provider("gemini", s_empty)
    assert exc2.value.code == "ai_not_configured"

    s_both = _base_settings(groq_api_key="gsk_test", gemini_api_key="gem_test")
    assert isinstance(create_provider("groq", s_both), GroqProvider)
    assert isinstance(create_provider("gemini", s_both), GeminiProvider)


def test_groq_adapter_success_and_errors(monkeypatch) -> None:
    class FakeCompletions:
        def __init__(self, fn):
            self._fn = fn

        def create(self, **kwargs):
            return self._fn(**kwargs)

    class FakeGroq:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions(handler))

    def handler(**_kwargs):
        return SimpleNamespace(
            model="openai/gpt-oss-120b",
            choices=[SimpleNamespace(message=SimpleNamespace(content=_sample_profile_json()))],
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=80),
        )

    monkeypatch.setattr(groq, "Groq", FakeGroq)
    provider = GroqProvider(api_key="gsk_test")
    req = StructuredGenerationRequest(
        system_instructions="sys",
        user_prompt="usr",
        response_schema=CandidateProfileData,
        schema_name="CandidateProfileData",
    )
    res = provider.generate_structured(req)
    assert res.provider == "groq"
    assert res.usage.input_tokens == 120
    assert res.usage.output_tokens == 80

    # Invalid JSON -> ai_invalid_response
    def bad_json(**_kwargs):
        return SimpleNamespace(
            model="openai/gpt-oss-120b",
            choices=[SimpleNamespace(message=SimpleNamespace(content="not-json"))],
            usage=None,
        )

    FakeGroq_bad = type(
        "FG",
        (),
        {
            "__init__": lambda self, **kw: setattr(
                self, "chat", SimpleNamespace(completions=FakeCompletions(bad_json))
            )
        },
    )
    monkeypatch.setattr(groq, "Groq", FakeGroq_bad)
    with pytest.raises(AIProviderError) as exc_bad:
        provider.generate_structured(req)
    assert exc_bad.value.code == "ai_invalid_response"

    # Rate limit -> retryable ai_rate_limited
    req_obj = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp_obj = httpx.Response(429, request=req_obj, headers={"retry-after": "1"})

    def rate_err(**_kwargs):
        raise groq.RateLimitError("rate limited", response=resp_obj, body=None)

    FakeGroq_rl = type(
        "FGRL",
        (),
        {
            "__init__": lambda self, **kw: setattr(
                self, "chat", SimpleNamespace(completions=FakeCompletions(rate_err))
            )
        },
    )
    monkeypatch.setattr(groq, "Groq", FakeGroq_rl)
    with pytest.raises(AIProviderError) as exc_rl:
        provider.generate_structured(req)
    assert exc_rl.value.code == "ai_rate_limited"
    assert exc_rl.value.retryable is True


def test_gemini_adapter_success_and_errors(monkeypatch) -> None:
    from google import genai

    state = {"mode": "ok"}

    class FakeModels:
        def generate_content(self, **_kwargs):
            if state["mode"] == "ok":
                return SimpleNamespace(
                    text=_sample_profile_json(),
                    usage_metadata=SimpleNamespace(
                        prompt_token_count=90, candidates_token_count=60
                    ),
                )
            if state["mode"] == "auth":
                raise genai_errors.APIError(401, {"error": {"message": "bad key"}}, None)
            if state["mode"] == "schema":
                return SimpleNamespace(
                    text=json.dumps({"technical_skills": "wrong-type"}), usage_metadata=None
                )
            raise TimeoutError("timed out")

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)
    provider = GeminiProvider(api_key="gem_test")
    req = StructuredGenerationRequest(
        system_instructions="sys",
        user_prompt="usr",
        response_schema=CandidateProfileData,
        schema_name="CandidateProfileData",
    )

    res = provider.generate_structured(req)
    assert res.provider == "gemini"
    assert res.usage.input_tokens == 90

    state["mode"] = "auth"
    with pytest.raises(AIProviderError) as exc_auth:
        provider.generate_structured(req)
    assert exc_auth.value.code == "ai_invalid_credentials"
    assert exc_auth.value.retryable is False

    state["mode"] = "schema"
    with pytest.raises(AIProviderError) as exc_schema:
        provider.generate_structured(req)
    assert exc_schema.value.code == "ai_invalid_response"

    state["mode"] = "timeout"
    with pytest.raises(AIProviderError) as exc_to:
        provider.generate_structured(req)
    assert exc_to.value.code == "ai_timeout"


def test_service_retries_and_explicit_fallback(monkeypatch) -> None:
    settings = _base_settings(
        groq_api_key="gsk_test",
        gemini_api_key="gem_test",
        ai_max_retries=1,
        ai_fallback_enabled=False,
    )
    calls = {"groq": 0, "gemini": 0}

    class FailingGroq:
        provider_name = "groq"
        default_model = "openai/gpt-oss-120b"

        def generate_structured(self, _req):
            calls["groq"] += 1
            raise AIProviderError(
                "ai_provider_unavailable", "down", status_code=503, retryable=True
            )

    class OkGemini:
        provider_name = "gemini"
        default_model = "gemini-3.5-flash"

        def generate_structured(self, _req):
            calls["gemini"] += 1
            return StructuredGenerationResult(
                provider="gemini",
                model="gemini-3.5-flash",
                parsed=CandidateProfileData(),
                usage=AIUsageMetadata(10, 10, 50),
            )

    monkeypatch.setattr(
        "app.ai.service.create_provider",
        lambda name, _s: FailingGroq() if name == "groq" else OkGemini(),
    )
    monkeypatch.setattr("app.ai.service.time.sleep", lambda _d: None)

    req = StructuredGenerationRequest(
        system_instructions="s",
        user_prompt="u",
        response_schema=CandidateProfileData,
        schema_name="CandidateProfileData",
    )

    # Disabled fallback by default
    with pytest.raises(AIProviderError):
        AIService(settings).generate_structured(req, allow_fallback=True)
    assert calls["groq"] == 2
    assert calls["gemini"] == 0

    # Explicitly enabled fallback + allow_fallback=True
    calls["groq"] = 0
    settings_fb = _base_settings(
        groq_api_key="gsk_test",
        gemini_api_key="gem_test",
        ai_max_retries=1,
        ai_fallback_enabled=True,
    )
    outcome = AIService(settings_fb).generate_structured(req, allow_fallback=True)
    assert outcome.used_fallback is True
    assert outcome.result.provider == "gemini"
    assert calls["gemini"] == 1


def test_privacy_filtering_and_input_size_limits() -> None:
    sections = [
        {
            "section_type": "contact_information",
            "heading": "Contact",
            "content": "Jordan Candidate\njordan@example.test\n+1 555-123-4567",
            "char_start": 0,
            "char_end": 50,
            "confidence": 0.95,
        },
        {
            "section_type": "technical_skills",
            "heading": "Skills",
            "content": "Python, C++, .NET | reach me at alt@example.test",
            "char_start": 51,
            "char_end": 100,
            "confidence": 0.95,
        },
    ]
    prepared = prepare_resume_for_ai(
        normalized_text="...", detected_sections=sections, max_input_chars=5000
    )
    assert "jordan@example.test" not in prepared.prompt_text
    assert "555-123-4567" not in prepared.prompt_text
    assert "alt@example.test" not in prepared.prompt_text
    assert "[EMAIL_REDACTED]" in prepared.prompt_text
    assert "Python, C++, .NET" in prepared.prompt_text

    with pytest.raises(AIProviderError) as exc:
        prepare_resume_for_ai(normalized_text="...", detected_sections=sections, max_input_chars=10)
    assert exc.value.code == "ai_input_too_large"


def test_resume_privacy_keeps_structured_employment_years_but_redacts_phone_numbers() -> None:
    sections = [
        DetectedSection(
            section_type="work_experience",
            content=(
                "Backend Engineer | Fictional Library Lab | 2023-2025\n"
                "Maintained catalogue endpoints.\n"
                "Reception | Phone: | 2024-2026\n"
                "For a reference call +1 (555) 123-4567."
            ),
            char_start=0,
            char_end=180,
            confidence=0.95,
        ).model_dump(),
        DetectedSection(
            section_type="unclassified",
            content="Short number: 2021-2022",
            char_start=181,
            char_end=204,
            confidence=0.4,
        ).model_dump(),
    ]

    prepared = prepare_resume_for_ai(
        normalized_text="", detected_sections=sections, max_input_chars=5000
    )

    for text in (prepared.prompt_text, prepared.grounding_corpus):
        assert "Backend Engineer | Fictional Library Lab | 2023-2025" in text
        assert "2024-2026" not in text
        assert "123-4567" not in text
        assert "2021-2022" not in text
        assert text.count("[PHONE_REDACTED]") == 3


def test_evidence_grounding_removes_unsupported_claims() -> None:
    profile = CandidateProfileData(
        technical_skills=[
            TechnicalSkill(
                name="Python",
                evidence_references=[
                    EvidenceReference(
                        source_section_id="section_1", source_excerpt="Python, FastAPI"
                    )
                ],
            ),
            TechnicalSkill(
                name="Kubernetes",
                evidence_references=[
                    EvidenceReference(
                        source_section_id="section_1",
                        source_excerpt="Managed 50 Kubernetes clusters",
                    )
                ],
            ),
        ],
        work_experience=[
            ExperienceEntry(
                organization="Hallucinated Corp",
                job_title="Staff Architect",
                evidence_references=[
                    EvidenceReference(
                        source_section_id="section_2", source_excerpt="Led 100 engineers"
                    )
                ],
            )
        ],
    )
    grounded = validate_and_ground_profile(
        profile,
        grounding_corpus="Skills\nPython, FastAPI, PostgreSQL",
        valid_section_ids={"section_1"},
    )
    assert [s.name for s in grounded.technical_skills] == ["Python"]
    assert grounded.work_experience == []
    assert any(w.code == "unsupported_claim_removed" for w in grounded.warnings)


@pytest.fixture
def profile_api_harness(monkeypatch):
    settings = _base_settings(groq_api_key="gsk_test")
    app = create_app(settings)
    current_user = {"user": AuthenticatedUser(USER_A, "a@example.test", "User A")}
    app.app.dependency_overrides[require_user] = lambda: current_user["user"]
    app.app.dependency_overrides[get_db] = lambda: object()

    resume_id = uuid4()
    resumes = {
        resume_id: SimpleNamespace(
            id=resume_id,
            user_id=USER_A,
            checksum="chk-1",
            processing_status="completed",
        )
    }
    extractions = {
        resume_id: SimpleNamespace(
            resume_id=resume_id,
            normalized_text=(
                "Skills\nPython, FastAPI, PostgreSQL\nExperience\nBackend Intern at Example Lab"
            ),
            detected_sections=[
                {
                    "section_type": "technical_skills",
                    "heading": "Skills",
                    "content": "Python, FastAPI, PostgreSQL",
                    "page_start": 1,
                    "page_end": 1,
                    "paragraph_start": None,
                    "paragraph_end": None,
                    "char_start": 0,
                    "char_end": 34,
                    "confidence": 0.95,
                },
                {
                    "section_type": "work_experience",
                    "heading": "Experience",
                    "content": "Backend Intern at Example Lab",
                    "page_start": 1,
                    "page_end": 1,
                    "paragraph_start": None,
                    "paragraph_end": None,
                    "char_start": 35,
                    "char_end": 65,
                    "confidence": 0.95,
                },
            ],
            extraction_metadata={"is_image_only": False},
        )
    }
    profiles: dict[UUID, SimpleNamespace] = {}
    usage_logs: list[dict] = []
    ai_calls = {"count": 0}

    class FakeSession:
        def execute(self, *_args, **_kwargs):
            return None

        def expunge(self, *_args, **_kwargs):
            return None

    class FakeFactory:
        @contextmanager
        def begin(self):
            yield FakeSession()

    app.app.state.database_sessions = FakeFactory()

    monkeypatch.setattr(
        cp_service.resume_repo,
        "get_extraction_for_user",
        lambda _s, uid, rid: (
            (resumes[rid], extractions[rid])
            if rid in resumes and resumes[rid].user_id == uid
            else None
        ),
    )

    def get_by_resume(_s, uid, rid):
        for p in profiles.values():
            if p.user_id == uid and p.resume_id == rid:
                return p
        return None

    def get_by_id(_s, uid, pid):
        p = profiles.get(pid)
        return p if p and p.user_id == uid else None

    def upsert(
        _s,
        *,
        user_id,
        resume_id,
        profile_data,
        generation_status,
        provider,
        model,
        prompt_version,
        source_checksum,
    ):
        now = datetime.now(UTC)
        payload = profile_data.model_dump(mode="json")
        existing = get_by_resume(_s, user_id, resume_id)
        if existing is None:
            rec = SimpleNamespace(
                id=uuid4(),
                user_id=user_id,
                resume_id=resume_id,
                schema_version=CANDIDATE_PROFILE_SCHEMA_VERSION,
                profile_data=payload,
                original_ai_profile_data=payload,
                pending_ai_profile_data=None,
                review_status="needs_review",
                generation_status=generation_status,
                provider=provider,
                model=model,
                prompt_version=prompt_version,
                source_checksum=source_checksum,
                created_at=now,
                updated_at=now,
                confirmed_at=None,
            )
            profiles[rec.id] = rec
            return rec
        if existing.review_status in {"corrected", "confirmed"}:
            existing.pending_ai_profile_data = payload
            existing.updated_at = now
        else:
            existing.profile_data = payload
            existing.original_ai_profile_data = payload
            existing.updated_at = now
        return existing

    def update_data(_s, uid, pid, profile_data):
        rec = get_by_id(_s, uid, pid)
        if not rec:
            return None
        rec.profile_data = profile_data.model_dump(mode="json")
        rec.review_status = "corrected"
        rec.confirmed_at = None
        rec.updated_at = datetime.now(UTC)
        return rec

    def confirm(_s, uid, pid):
        rec = get_by_id(_s, uid, pid)
        if not rec:
            return None
        rec.review_status = "confirmed"
        rec.confirmed_at = datetime.now(UTC)
        return rec

    def accept_regen(_s, uid, pid):
        rec = get_by_id(_s, uid, pid)
        if not rec or rec.pending_ai_profile_data is None:
            return None
        rec.profile_data = rec.pending_ai_profile_data
        rec.original_ai_profile_data = rec.pending_ai_profile_data
        rec.pending_ai_profile_data = None
        rec.review_status = "needs_review"
        rec.confirmed_at = None
        return rec

    monkeypatch.setattr(cp_service.cp_repo, "get_candidate_profile_by_resume", get_by_resume)
    monkeypatch.setattr(cp_service.cp_repo, "get_candidate_profile_by_id", get_by_id)
    monkeypatch.setattr(cp_service.cp_repo, "upsert_generated_candidate_profile", upsert)
    monkeypatch.setattr(cp_service.cp_repo, "update_candidate_profile_data", update_data)
    monkeypatch.setattr(cp_service.cp_repo, "confirm_candidate_profile", confirm)
    monkeypatch.setattr(cp_service.cp_repo, "accept_pending_regeneration", accept_regen)
    monkeypatch.setattr(
        cp_service.cp_repo,
        "record_ai_usage_log",
        lambda _s, **kw: usage_logs.append(kw),
    )

    from app.api.v1 import candidate_profiles as cp_api

    monkeypatch.setattr(cp_api.cp_repo, "get_candidate_profile_by_resume", get_by_resume)
    monkeypatch.setattr(cp_api.cp_repo, "get_candidate_profile_by_id", get_by_id)
    monkeypatch.setattr(cp_api.cp_repo, "update_candidate_profile_data", update_data)
    monkeypatch.setattr(cp_api.cp_repo, "confirm_candidate_profile", confirm)
    monkeypatch.setattr(cp_api.cp_repo, "accept_pending_regeneration", accept_regen)

    def fake_generate(_self, _req, allow_fallback=False):
        _ = allow_fallback
        ai_calls["count"] += 1
        parsed = CandidateProfileData.model_validate_json(_sample_profile_json())
        return SimpleNamespace(
            result=StructuredGenerationResult(
                provider="groq",
                model="openai/gpt-oss-120b",
                parsed=parsed,
                usage=AIUsageMetadata(100, 80, 150),
            ),
            retry_count=0,
            used_fallback=False,
        )

    monkeypatch.setattr(cp_service.AIService, "generate_structured", fake_generate)

    return SimpleNamespace(
        client=TestClient(app),
        resume_id=resume_id,
        extractions=extractions,
        current_user=current_user,
        ai_calls=ai_calls,
        usage_logs=usage_logs,
    )


def test_candidate_profile_lifecycle_caching_regeneration_and_ownership(
    profile_api_harness,
) -> None:
    client = profile_api_harness.client
    rid = profile_api_harness.resume_id

    # Capabilities check
    cap = client.get("/api/v1/ai/capabilities")
    assert cap.status_code == 200
    assert cap.json()["available"] is True
    assert cap.json()["primary_provider"] == "groq"

    # Consent required
    no_consent = client.post(
        f"/api/v1/resumes/{rid}/candidate-profile/generate",
        json={"consent_external_ai": False},
    )
    assert no_consent.status_code == 422
    assert no_consent.json()["error"]["code"] == "ai_consent_required"

    # Generate
    gen = client.post(
        f"/api/v1/resumes/{rid}/candidate-profile/generate",
        json={"consent_external_ai": True},
    )
    assert gen.status_code == 200
    body = gen.json()
    pid = body["id"]
    assert body["review_status"] == "needs_review"
    assert body["prompt_version"] == PROMPT_VERSION
    assert profile_api_harness.ai_calls["count"] == 1
    assert len(profile_api_harness.usage_logs) == 1

    # Cached second call does not invoke LLM again
    gen2 = client.post(
        f"/api/v1/resumes/{rid}/candidate-profile/generate",
        json={"consent_external_ai": True},
    )
    assert gen2.status_code == 200
    assert profile_api_harness.ai_calls["count"] == 1

    # Edit & Confirm
    updated_data = body["profile_data"]
    updated_data["professional_summary"] = "User-edited summary"
    patch = client.patch(f"/api/v1/candidate-profiles/{pid}", json={"profile_data": updated_data})
    assert patch.status_code == 200
    assert patch.json()["review_status"] == "corrected"

    conf = client.post(f"/api/v1/candidate-profiles/{pid}/confirm")
    assert conf.status_code == 200
    assert conf.json()["review_status"] == "confirmed"

    # Regenerate preserves confirmed profile in profile_data and stages pending_ai_profile_data
    regen = client.post(
        f"/api/v1/candidate-profiles/{pid}/regenerate",
        json={"consent_external_ai": True},
    )
    assert regen.status_code == 200
    assert regen.json()["profile_data"]["professional_summary"] == "User-edited summary"
    assert regen.json()["pending_ai_profile_data"] is not None

    # Accept regeneration
    acc = client.post(f"/api/v1/candidate-profiles/{pid}/accept-regeneration")
    assert acc.status_code == 200
    assert acc.json()["pending_ai_profile_data"] is None
    assert acc.json()["review_status"] == "needs_review"

    # Cross-account access denied (User B)
    profile_api_harness.current_user["user"] = AuthenticatedUser(USER_B, "b@example.test", "User B")
    assert client.get(f"/api/v1/resumes/{rid}/candidate-profile").status_code == 404
    assert client.get(f"/api/v1/candidate-profiles/{pid}").status_code == 404
    assert (
        client.patch(
            f"/api/v1/candidate-profiles/{pid}", json={"profile_data": updated_data}
        ).status_code
        == 404
    )
    assert client.post(f"/api/v1/candidate-profiles/{pid}/confirm").status_code == 404

    # Unusable image-only extraction
    profile_api_harness.current_user["user"] = AuthenticatedUser(USER_A, "a@example.test", "User A")
    profile_api_harness.extractions[rid].extraction_metadata = {"is_image_only": True}
    unusable = client.post(
        f"/api/v1/resumes/{rid}/candidate-profile/generate",
        json={"consent_external_ai": True},
    )
    assert unusable.status_code == 422
    assert unusable.json()["error"]["code"] == "unusable_resume_extraction"
