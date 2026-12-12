import io
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.v1 import resumes as resumes_api
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.errors import ApiError
from app.core.settings import Settings
from app.main import create_app
from app.models.resume import MAX_RESUME_BYTES
from app.services.pdf_parser import DocumentParseError, parse_pdf
from app.services.section_detector import detect_sections
from app.services.text_normalizer import normalize_resume_text

USER_A = UUID("d9b60b49-91da-46c0-b323-7c765c8d342a")
USER_B = UUID("66f9e860-1074-4982-aa73-d891fdb98136")

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_synthetic_pdf(
    text: str = "", *, password: str | None = None, image_only: bool = False
) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if image_only:
        # Insert a tiny 2x2 RGB pixmap with no text.
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2, 2), False)
        pix.set_rect(pix.irect, (200, 200, 200))
        page.insert_image(pymupdf.Rect(50, 50, 150, 150), pixmap=pix)
    elif text:
        page.insert_text((72, 72), text)
    if password:
        buf = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password,
        )
    else:
        buf = doc.tobytes()
    doc.close()
    return buf


def make_synthetic_docx(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    document = docx.Document()
    for line in paragraphs:
        document.add_paragraph(line)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


@pytest.fixture
def app():
    return create_app(
        Settings(
            _env_file=None,
            app_env="test",
            database_url=None,
            supabase_url="https://example.supabase.co",
            supabase_publishable_key="sb_publishable_test_key",
            cors_allowed_origins=["http://localhost:3000"],
        )
    )


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/v1/resumes"),
        ("GET", "/api/v1/resumes"),
        ("GET", f"/api/v1/resumes/{USER_A}"),
        ("GET", f"/api/v1/resumes/{USER_A}/extraction"),
        ("GET", f"/api/v1/resumes/{USER_A}/download"),
        ("PATCH", f"/api/v1/resumes/{USER_A}"),
        ("DELETE", f"/api/v1/resumes/{USER_A}"),
    ],
)
def test_resume_endpoints_require_auth(app, method, path) -> None:
    response = TestClient(app).request(method, path)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_text_normalization_preserves_technical_tokens() -> None:
    raw = (
        "Jordan\u00a0Candidate\r\n"
        "\u2022 Built C++, C#, .NET, and Node.js v20.11.0 services (99.9% uptime)\r\n\r\n\r\n"
        "Email: jordan@example.test | https://example.test/portfolio | 2024-01 - 2025-12"
    )
    normalized = normalize_resume_text(raw)
    assert "C++" in normalized
    assert "C#" in normalized
    assert ".NET" in normalized
    assert "Node.js v20.11.0" in normalized
    assert "99.9%" in normalized
    assert "jordan@example.test" in normalized
    assert "https://example.test/portfolio" in normalized
    assert "2024-01 - 2025-12" in normalized
    assert "- Built C++" in normalized
    assert "\r" not in normalized
    assert "\n\n\n" not in normalized


def test_section_detection_and_unclassified_fallback() -> None:
    text = (
        "Jordan Candidate\n"
        "Professional Summary\n"
        "Backend engineer focused on Python APIs.\n"
        "Technical Skills\n"
        "Python, FastAPI, PostgreSQL\n"
        "Experience\n"
        "- Built REST APIs\n"
        "Projects\n"
        "- RoleFit Demo\n"
    )
    sections, warnings = detect_sections(text)
    types = [s.section_type for s in sections]
    assert "professional_summary" in types
    assert "technical_skills" in types
    assert "work_experience" in types
    assert "projects" in types
    assert warnings == []

    plain_sections, plain_warnings = detect_sections("Random line without headings\nAnother line")
    assert len(plain_sections) == 1
    assert plain_sections[0].section_type == "unclassified"
    assert any(w.code == "no_section_headings_detected" for w in plain_warnings)


def test_pdf_password_and_image_only_handling() -> None:
    locked = make_synthetic_pdf("Secret", password="pass")
    with pytest.raises(DocumentParseError) as exc_info:
        parse_pdf(locked)
    assert exc_info.value.code == "password_protected_pdf"

    scanned = make_synthetic_pdf(image_only=True)
    parsed = parse_pdf(scanned)
    assert parsed.metadata.is_image_only is True
    assert any(w.code == "image_only_pdf" for w in parsed.warnings)


@pytest.fixture
def resume_harness(app, monkeypatch):
    current_user = {"user": AuthenticatedUser(USER_A, "a@example.test", "User A")}
    app.app.dependency_overrides[require_user] = lambda: current_user["user"]
    app.app.dependency_overrides[get_db] = lambda: object()

    stored_objects: dict[str, bytes] = {}
    db_resumes: dict[UUID, SimpleNamespace] = {}
    db_extractions: dict[UUID, SimpleNamespace] = {}
    storage_control = {"fail_upload": False, "fail_db": False}

    def fake_upload(_settings, _token, path, data, _content_type):
        if storage_control["fail_upload"]:
            raise ApiError(503, "storage_unavailable", "Resume storage is temporarily unavailable.")
        stored_objects[path] = data

    def fake_sign(_settings, _token, path, expires_in=120):
        return f"https://example.supabase.co/storage/v1/object/sign/resumes/{path}?token=signed"

    def fake_delete(_settings, _token, path):
        stored_objects.pop(path, None)

    monkeypatch.setattr(resumes_api.storage, "upload_resume_object", fake_upload)
    monkeypatch.setattr(resumes_api.storage, "create_signed_download_url", fake_sign)
    monkeypatch.setattr(resumes_api.storage, "delete_resume_object", fake_delete)

    def fake_get_by_checksum(_session, user_id, checksum):
        for r in db_resumes.values():
            if r.user_id == user_id and r.checksum == checksum:
                return r
        return None

    def fake_create(_session, *, resume_id, user_id, storage_path, upload, display_name, processed):
        if storage_control["fail_db"]:
            raise OperationalError("INSERT", {}, RuntimeError("db down"))
        now = datetime.now(UTC)
        resume = SimpleNamespace(
            id=resume_id,
            user_id=user_id,
            original_filename=upload.original_filename,
            display_name=display_name,
            storage_path=storage_path,
            content_type=upload.content_type,
            file_size=upload.file_size,
            checksum=upload.checksum,
            processing_status=processed.processing_status,
            processing_error=None,
            created_at=now,
            updated_at=now,
        )
        extraction = SimpleNamespace(
            id=uuid4(),
            resume_id=resume_id,
            user_id=user_id,
            extraction_method=processed.extraction_method,
            parser_version=processed.parser_version,
            raw_text=processed.raw_text,
            normalized_text=processed.normalized_text,
            detected_sections=[s.model_dump() for s in processed.detected_sections],
            extraction_metadata=processed.metadata.model_dump(),
            warnings=[w.model_dump() for w in processed.warnings],
            created_at=now,
            updated_at=now,
        )
        db_resumes[resume_id] = resume
        db_extractions[resume_id] = extraction
        return resume, extraction

    def fake_list(_session, user_id, *, limit=20, offset=0):
        owned = [r for r in db_resumes.values() if r.user_id == user_id]
        owned.sort(key=lambda r: r.created_at, reverse=True)
        return owned[offset : offset + limit], len(owned)

    def fake_get(_session, user_id, resume_id):
        r = db_resumes.get(resume_id)
        return r if r and r.user_id == user_id else None

    def fake_get_extraction(_session, user_id, resume_id):
        r = fake_get(_session, user_id, resume_id)
        if not r:
            return None
        return r, db_extractions[resume_id]

    def fake_rename(_session, user_id, resume_id, display_name):
        r = fake_get(_session, user_id, resume_id)
        if not r:
            return None
        r.display_name = display_name
        r.updated_at = datetime.now(UTC)
        return r

    def fake_delete_db(_session, user_id, resume_id):
        r = fake_get(_session, user_id, resume_id)
        if not r:
            return None
        db_resumes.pop(resume_id, None)
        db_extractions.pop(resume_id, None)
        return r

    monkeypatch.setattr(resumes_api.resume_repo, "get_resume_by_checksum", fake_get_by_checksum)
    monkeypatch.setattr(resumes_api.resume_repo, "create_resume_with_extraction", fake_create)
    monkeypatch.setattr(resumes_api.resume_repo, "list_resumes", fake_list)
    monkeypatch.setattr(resumes_api.resume_repo, "get_resume_for_user", fake_get)
    monkeypatch.setattr(resumes_api.resume_repo, "get_extraction_for_user", fake_get_extraction)
    monkeypatch.setattr(resumes_api.resume_repo, "rename_resume", fake_rename)
    monkeypatch.setattr(resumes_api.resume_repo, "delete_resume", fake_delete_db)

    return SimpleNamespace(
        client=TestClient(app, raise_server_exceptions=False),
        current_user=current_user,
        stored_objects=stored_objects,
        db_resumes=db_resumes,
        storage_control=storage_control,
    )


def test_pdf_upload_extraction_manage_and_ownership(resume_harness) -> None:
    client = resume_harness.client
    pdf_bytes = make_synthetic_pdf(
        "Jordan Candidate\nSummary\nSoftware graduate\nSkills\nPython, FastAPI\nEducation\nBSc CS"
    )
    res = client.post(
        "/api/v1/resumes",
        headers={"Authorization": "Bearer tok-a"},
        files={"file": ("../my resume.pdf", pdf_bytes, PDF_MIME)},
    )
    assert res.status_code == 201
    body = res.json()
    resume_id = body["id"]
    assert body["original_filename"] == "my_resume.pdf"
    assert body["processing_status"] == "completed"
    assert len(resume_harness.stored_objects) == 1

    # Duplicate upload rejected with 409
    dup = client.post(
        "/api/v1/resumes",
        headers={"Authorization": "Bearer tok-a"},
        files={"file": ("copy.pdf", pdf_bytes, PDF_MIME)},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "duplicate_resume"

    # Extraction retrieval
    ext = client.get(f"/api/v1/resumes/{resume_id}/extraction")
    assert ext.status_code == 200
    ext_json = ext.json()
    assert ext_json["extraction_method"] == "pymupdf"
    assert ext_json["document_metadata"]["page_count"] == 1
    assert any(s["section_type"] == "technical_skills" for s in ext_json["detected_sections"])

    # List, get, rename, download
    listed = client.get("/api/v1/resumes?limit=10&offset=0").json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == resume_id

    assert client.get(f"/api/v1/resumes/{resume_id}").status_code == 200

    renamed = client.patch(
        f"/api/v1/resumes/{resume_id}",
        json={"display_name": "  Backend Grad Resume  "},
    )
    assert renamed.status_code == 200
    assert renamed.json()["display_name"] == "Backend Grad Resume"
    assert renamed.json()["original_filename"] == "my_resume.pdf"

    dl = client.get(f"/api/v1/resumes/{resume_id}/download")
    assert dl.status_code == 200
    assert "signed" in dl.json()["signed_url"]

    # Cross-account ownership denial (User B)
    resume_harness.current_user["user"] = AuthenticatedUser(USER_B, "b@example.test", "User B")
    assert client.get("/api/v1/resumes").json()["total"] == 0
    for method, path in (
        ("GET", f"/api/v1/resumes/{resume_id}"),
        ("GET", f"/api/v1/resumes/{resume_id}/extraction"),
        ("GET", f"/api/v1/resumes/{resume_id}/download"),
        ("PATCH", f"/api/v1/resumes/{resume_id}"),
        ("DELETE", f"/api/v1/resumes/{resume_id}"),
    ):
        kwargs = {"json": {"display_name": "Hijack"}} if method == "PATCH" else {}
        resp = client.request(method, path, **kwargs)
        assert resp.status_code == 404

    # User A deletes cleanly
    resume_harness.current_user["user"] = AuthenticatedUser(USER_A, "a@example.test", "User A")
    deleted = client.delete(f"/api/v1/resumes/{resume_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"id": resume_id, "deleted": True}
    assert len(resume_harness.stored_objects) == 0
    assert len(resume_harness.db_resumes) == 0


def test_docx_with_tables_upload_and_extraction(resume_harness) -> None:
    docx_bytes = make_synthetic_docx(
        paragraphs=["Alex Graduate", "Experience", "Intern at Example Lab"],
        table_rows=[["Skill", "Level"], ["PostgreSQL", "Intermediate"]],
    )
    res = resume_harness.client.post(
        "/api/v1/resumes",
        files={"file": ("alex.docx", docx_bytes, DOCX_MIME)},
    )
    assert res.status_code == 201
    resume_id = res.json()["id"]
    ext = resume_harness.client.get(f"/api/v1/resumes/{resume_id}/extraction").json()
    assert ext["extraction_method"] == "python_docx"
    assert ext["document_metadata"]["table_count"] == 1
    assert "PostgreSQL | Intermediate" in ext["normalized_text"]


def test_invalid_uploads_rejected(resume_harness) -> None:
    client = resume_harness.client

    # Empty
    r_empty = client.post("/api/v1/resumes", files={"file": ("empty.pdf", b"", PDF_MIME)})
    assert r_empty.status_code == 422
    assert r_empty.json()["error"]["code"] == "empty_file"

    # Unsupported extension
    r_ext = client.post("/api/v1/resumes", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r_ext.status_code == 422
    assert r_ext.json()["error"]["code"] == "unsupported_file_type"

    # Oversized
    r_big = client.post(
        "/api/v1/resumes",
        files={"file": ("big.pdf", b"%PDF-" + b"0" * MAX_RESUME_BYTES, PDF_MIME)},
    )
    assert r_big.status_code == 413
    assert r_big.json()["error"]["code"] == "file_too_large"

    # Corrupted PDF
    r_bad_pdf = client.post(
        "/api/v1/resumes",
        files={"file": ("bad.pdf", b"%PDF-1.4\ncorrupted-bytes", PDF_MIME)},
    )
    assert r_bad_pdf.status_code == 422
    assert r_bad_pdf.json()["error"]["code"] == "corrupted_document"

    # Corrupted DOCX
    r_bad_docx = client.post(
        "/api/v1/resumes",
        files={"file": ("bad.docx", b"not-a-zip", DOCX_MIME)},
    )
    assert r_bad_docx.status_code == 422
    assert r_bad_docx.json()["error"]["code"] == "corrupted_document"


def test_storage_and_database_failure_compensation(resume_harness) -> None:
    pdf_bytes = make_synthetic_pdf("Skills\nPython")

    # Storage failure leaves zero DB records
    resume_harness.storage_control["fail_upload"] = True
    r_store = resume_harness.client.post(
        "/api/v1/resumes",
        files={"file": ("s.pdf", pdf_bytes, PDF_MIME)},
    )
    assert r_store.status_code == 503
    assert len(resume_harness.db_resumes) == 0
    resume_harness.storage_control["fail_upload"] = False

    # DB failure compensates by deleting the uploaded storage object
    resume_harness.storage_control["fail_db"] = True
    r_db = resume_harness.client.post(
        "/api/v1/resumes",
        files={"file": ("d.pdf", pdf_bytes, PDF_MIME)},
    )
    assert r_db.status_code == 500
    assert len(resume_harness.stored_objects) == 0
