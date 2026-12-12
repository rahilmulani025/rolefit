from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import fitz
import pytest
from fastapi.testclient import TestClient

from app.ai.schemas.optimization import (
    ContactInformationBlock,
    DocumentEducationEntry,
    DocumentExperienceEntry,
    DocumentProjectEntry,
    DocumentSkillItem,
    ResumeDocumentData,
)
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings
from app.main import create_app
from app.services.documents.document_layout import prepare_resume_layout, safe_export_filename
from app.services.documents.document_validator import validate_generated_document
from app.services.documents.docx_renderer import render_docx_bytes
from app.services.documents.pdf_renderer import render_pdf_bytes
from app.services.documents.readability_assessor import assess_generated_document_readability
from app.services.documents.schemas import FormattingSettings, TemplateId
from app.services.documents.template_registry import (
    default_formatting_for_template,
    list_templates,
)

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
    )


def _graduate_doc() -> ResumeDocumentData:
    return ResumeDocumentData(
        contact_information=ContactInformationBlock(
            full_name="José Álvarez <Test>",
            email="jose@example.com",
            phone="+1-555-0142",
            links=["https://github.com/jose-alvarez-very-long-profile-url/portfolio"],
        ),
        professional_summary=(
            "Recent CS graduate building C++, C#, .NET, and Node.js systems (99.5% uptime)."
        ),
        technical_skills=[
            DocumentSkillItem(id="s1", name="C++"),
            DocumentSkillItem(id="s2", name="C#"),
            DocumentSkillItem(id="s3", name=".NET"),
            DocumentSkillItem(id="s4", name="Node.js"),
        ],
        education=[
            DocumentEducationEntry(
                id="e1",
                institution="State Polytechnic University",
                degree="B.S. Computer Science",
                start_date="2021",
                end_date="2025",
            )
        ],
        projects=[
            DocumentProjectEntry(
                id="p1",
                title="Distributed Task Queue",
                description="Built a fault-tolerant worker pool in C++ & Node.js.",
                responsibilities=["Implemented retry backoff & health checks."],
            )
        ],
    )


def _experienced_multipage_doc() -> ResumeDocumentData:
    experiences = [
        DocumentExperienceEntry(
            id=f"exp-{i}",
            organization=f"Enterprise Systems {i}",
            job_title="Senior Software Engineer",
            start_date=f"20{10 + i}-01",
            end_date=f"20{11 + i}-12",
            responsibilities=[
                f"Designed backend services and PostgreSQL schemas for module {i} "
                "with automated CI/CD pipelines.",
                f"Maintained REST APIs and reduced query overhead in service layer {i} "
                "across regional clusters.",
                f"Collaborated with product teams on API contracts, observability, "
                f"and incident runbooks for release {i}.",
            ],
            technologies=["Python", "FastAPI", "PostgreSQL"],
        )
        for i in range(1, 10)
    ]
    return ResumeDocumentData(
        contact_information=ContactInformationBlock(
            full_name="Taylor Experienced",
            email="taylor@example.com",
        ),
        professional_summary=(
            "Experienced backend engineer specializing in distributed Python services."
        ),
        technical_skills=[
            DocumentSkillItem(id="s1", name="Python"),
            DocumentSkillItem(id="s2", name="FastAPI"),
            DocumentSkillItem(id="s3", name="PostgreSQL"),
        ],
        work_experience=experiences,
        education=[
            DocumentEducationEntry(
                id="e1",
                institution="Metro University",
                degree="M.S. Software Engineering",
                start_date="2010",
                end_date="2012",
            )
        ],
    )


def test_template_registry_and_formatting_validation() -> None:
    templates = list_templates()
    assert [t.template_id for t in templates] == ["classic", "modern", "graduate"]

    with pytest.raises(ValueError):
        FormattingSettings(body_font_size=5.0)  # Below readable minimum 9.0
    with pytest.raises(ValueError):
        FormattingSettings(accent_color="red")  # Invalid hex

    assert (
        safe_export_filename("../../etc/passwd", "Backend/Engineer", "pdf")
        == "etc_passwd_Backend_Engineer.pdf"
    )


@pytest.mark.parametrize("template_id", ["classic", "modern", "graduate"])
@pytest.mark.parametrize("output_format", ["pdf", "docx"])
def test_six_template_format_combinations_validate_and_preserve_content(
    template_id: TemplateId,
    output_format: str,
) -> None:
    doc = _graduate_doc()
    formatting = default_formatting_for_template(template_id)
    layout = prepare_resume_layout(
        doc=doc,
        template_id=template_id,
        formatting=formatting,
    )
    if output_format == "pdf":
        binary, warnings = render_pdf_bytes(layout=layout, formatting=formatting)
    else:
        binary, warnings = render_docx_bytes(layout=layout, formatting=formatting)

    parsed = validate_generated_document(
        data=binary,
        output_format=output_format,  # type: ignore[arg-type]
        layout=layout,
        initial_warnings=warnings,
    )
    assert parsed.validation.valid is True, parsed.validation.errors
    assert "C++" in parsed.normalized_text
    assert "C#" in parsed.normalized_text
    assert ".NET" in parsed.normalized_text
    assert "Node.js" in parsed.normalized_text
    assert "99.5%" in parsed.normalized_text
    assert "ai_extracted" not in parsed.normalized_text.lower()

    readability = assess_generated_document_readability(
        parsed_doc=parsed,
        output_format=output_format,  # type: ignore[arg-type]
    )
    assert readability.machine_readable_text is True
    assert readability.ats_readability_score > 0
    if output_format == "docx":
        assert readability.page_count is None
    else:
        assert readability.page_count is not None and readability.page_count >= 1


def test_multipage_pdf_and_a4_vs_letter_dimensions() -> None:
    doc = _experienced_multipage_doc()
    for page_size, expected_w, expected_h in [
        ("a4", 595.27, 841.89),
        ("letter", 612.0, 792.0),
    ]:
        fmt = FormattingSettings(page_size=page_size, show_page_numbers=True)  # type: ignore[arg-type]
        layout = prepare_resume_layout(doc=doc, template_id="modern", formatting=fmt)
        pdf_bytes, warnings = render_pdf_bytes(layout=layout, formatting=fmt)
        parsed = validate_generated_document(
            data=pdf_bytes,
            output_format="pdf",
            layout=layout,
            initial_warnings=warnings,
        )
        assert parsed.validation.valid is True
        assert parsed.validation.page_count is not None and parsed.validation.page_count >= 2
        with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
            rect = pdf[0].rect
            assert abs(rect.width - expected_w) < 2.0
            assert abs(rect.height - expected_h) < 2.0


def test_export_endpoints_ownership_persistence_and_immutability(monkeypatch) -> None:
    now = datetime.now(UTC)
    version_id = uuid4()
    resume_id = uuid4()
    doc = _graduate_doc()

    state: dict = {
        "versions": {
            version_id: SimpleNamespace(
                id=version_id,
                user_id=USER_A,
                resume_id=resume_id,
                optimization_session_id=None,
                analysis_id=None,
                version_name="Graduate v1",
                version_number=1,
                document_data=doc.model_dump(mode="json"),
                schema_version="1.0",
                score_snapshot=None,
                accepted_recommendation_ids=[],
                created_at=now,
                updated_at=now,
            )
        },
        "designs": {},
        "exports": [],
    }
    fake_resume = SimpleNamespace(id=resume_id, display_name="Graduate Resume")
    fake_target_job = SimpleNamespace(role_title="Software Engineer", company_name="Acme")

    class FakeSession:
        def commit(self) -> None:
            pass

    fake_db = FakeSession()

    from app.repositories import optimizations as opt_repo
    from app.repositories import resume_exports as export_repo

    monkeypatch.setattr(
        opt_repo,
        "get_resume_version_for_user",
        lambda _s, uid, vid: (
            (state["versions"][vid], fake_resume, fake_target_job)
            if vid in state["versions"] and state["versions"][vid].user_id == uid
            else None
        ),
    )
    monkeypatch.setattr(
        opt_repo,
        "next_resume_version_number",
        lambda _s, uid, rid: len(state["versions"]) + 1,
    )

    def fake_create_version(_s, **kwargs):
        vid = uuid4()
        ver = SimpleNamespace(id=vid, created_at=now, updated_at=now, **kwargs)
        state["versions"][vid] = ver
        return ver

    monkeypatch.setattr(opt_repo, "create_resume_version", fake_create_version)
    monkeypatch.setattr(
        export_repo,
        "get_design_for_version",
        lambda _s, uid, vid: state["designs"].get((uid, vid)),
    )

    def fake_upsert_design(_s, **kwargs):
        key = (kwargs["user_id"], kwargs["resume_version_id"])
        existing = state["designs"].get(key)
        if existing is None:
            design = SimpleNamespace(
                id=uuid4(),
                revision=1,
                created_at=now,
                updated_at=now,
                **kwargs,
            )
            state["designs"][key] = design
            return design
        existing.template_id = kwargs["template_id"]
        existing.template_version = kwargs["template_version"]
        existing.formatting_settings = kwargs["formatting_settings"]
        existing.section_order = kwargs["section_order"]
        existing.revision += 1
        return existing

    monkeypatch.setattr(export_repo, "upsert_design_for_version", fake_upsert_design)

    def fake_create_export(_s, **kwargs):
        rec = SimpleNamespace(id=uuid4(), created_at=now, **kwargs)
        state["exports"].append(rec)
        return rec

    monkeypatch.setattr(export_repo, "create_export_record", fake_create_export)
    monkeypatch.setattr(
        export_repo,
        "list_exports_for_version",
        lambda _s, uid, vid, limit=20, offset=0: (
            [e for e in state["exports"] if e.user_id == uid and e.resume_version_id == vid],
            sum(1 for e in state["exports"] if e.user_id == uid and e.resume_version_id == vid),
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

    # 1. Templates endpoint
    assert len(client.get("/api/v1/resume-templates").json()["items"]) == 3

    # 2. Get default design & update design with revision lock
    d_res = client.get(f"/api/v1/resume-versions/{version_id}/design")
    assert d_res.status_code == 200
    assert d_res.json()["revision"] == 1

    u_res = client.put(
        f"/api/v1/resume-versions/{version_id}/design",
        json={
            "template_id": "classic",
            "formatting_settings": default_formatting_for_template("classic").model_dump(
                mode="json"
            ),
            "section_order": ["professional_summary", "education", "projects", "technical_skills"],
            "expected_revision": 1,
        },
    )
    assert u_res.status_code == 200
    assert u_res.json()["revision"] == 2

    # Stale revision -> 409
    stale = client.put(
        f"/api/v1/resume-versions/{version_id}/design",
        json={
            "template_id": "modern",
            "formatting_settings": default_formatting_for_template("modern").model_dump(
                mode="json"
            ),
            "section_order": ["professional_summary"],
            "expected_revision": 1,
        },
    )
    assert stale.status_code == 409

    # 3. Preview PDF (not persisted in exports)
    prev_res = client.post(
        f"/api/v1/resume-versions/{version_id}/preview",
        json={"output_format": "pdf"},
    )
    assert prev_res.status_code == 200
    assert prev_res.headers["content-type"] == "application/pdf"
    assert prev_res.content.startswith(b"%PDF-")
    assert len(state["exports"]) == 0

    # 4. Export PDF & DOCX (persisted)
    pdf_res = client.post(
        f"/api/v1/resume-versions/{version_id}/exports",
        json={"output_format": "pdf"},
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert "X-RoleFit-Readability-Score" in pdf_res.headers

    docx_res = client.post(
        f"/api/v1/resume-versions/{version_id}/exports",
        json={"output_format": "docx"},
    )
    assert docx_res.status_code == 200
    assert (
        docx_res.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert docx_res.content.startswith(b"PK")
    assert client.get(f"/api/v1/resume-versions/{version_id}/exports").json()["total"] == 2

    # 5. Clone new version leaves original version immutable
    clone_res = client.post(
        f"/api/v1/resume-versions/{version_id}/clone-version",
        json={
            "version_name": "Graduate v2",
            "document_data": doc.model_copy(
                update={"professional_summary": "Updated summary."}
            ).model_dump(mode="json"),
        },
    )
    assert clone_res.status_code == 201
    assert state["versions"][version_id].document_data["professional_summary"] != "Updated summary."

    # 6. Cross-account denial (USER_B)
    active_user["user"] = AuthenticatedUser(id=USER_B, email="b@example.com", initial_name="User B")
    assert client.get(f"/api/v1/resume-versions/{version_id}/design").status_code == 404
    assert (
        client.post(
            f"/api/v1/resume-versions/{version_id}/exports",
            json={"output_format": "pdf"},
        ).status_code
        == 404
    )
