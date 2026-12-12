import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from app.models.resume import MAX_RESUME_BYTES
from app.schemas.resume import (
    DetectedSection,
    ExtractionMetadata,
    ExtractionWarning,
    ProcessingStatus,
)
from app.services.docx_parser import parse_docx
from app.services.pdf_parser import DocumentParseError, parse_pdf
from app.services.section_detector import detect_sections
from app.services.text_normalizer import normalize_resume_text

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

ALLOWED_EXTENSIONS = {
    ".pdf": PDF_MIME,
    ".docx": DOCX_MIME,
}

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    display_name: str
    extension: str
    content_type: str
    file_size: int
    checksum: str
    data: bytes


@dataclass(frozen=True)
class ProcessedResume:
    processing_status: ProcessingStatus
    extraction_method: str
    parser_version: str
    raw_text: str
    normalized_text: str
    detected_sections: list[DetectedSection]
    metadata: ExtractionMetadata
    warnings: list[ExtractionWarning]


def sanitize_filename(raw_name: str | None, fallback_ext: str) -> str:
    base = PurePosixPath((raw_name or "").replace("\\", "/")).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        return f"resume{fallback_ext}"
    return cleaned[:200]


def validate_upload(
    filename: str | None,
    content_type: str | None,
    data: bytes,
) -> ValidatedUpload:
    if not data:
        raise DocumentParseError("empty_file", "The uploaded file is empty.")

    if len(data) > MAX_RESUME_BYTES:
        raise DocumentParseError(
            "file_too_large",
            "Resume exceeds the 5 MB maximum size limit.",
            status_code=413,
        )

    lower_name = (filename or "").strip().lower()
    ext = ""
    for allowed_ext in ALLOWED_EXTENSIONS:
        if lower_name.endswith(allowed_ext):
            ext = allowed_ext
            break

    if not ext:
        raise DocumentParseError(
            "unsupported_file_type",
            "Unsupported file type. Upload a PDF (.pdf) or Word (.docx) resume.",
        )

    expected_mime = ALLOWED_EXTENSIONS[ext]
    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime and normalized_mime not in {
        expected_mime,
        "application/octet-stream",
    }:
        raise DocumentParseError(
            "mime_type_mismatch",
            f"Content type '{normalized_mime}' does not match {ext.upper()} resume format.",
        )

    safe_name = sanitize_filename(filename, ext)
    stem = safe_name[: -len(ext)].replace("_", " ").strip() or "Resume"
    display_name = stem[:150]
    checksum = hashlib.sha256(data).hexdigest()

    return ValidatedUpload(
        original_filename=safe_name,
        display_name=display_name,
        extension=ext,
        content_type=expected_mime,
        file_size=len(data),
        checksum=checksum,
        data=data,
    )


def process_resume_bytes(upload: ValidatedUpload) -> ProcessedResume:
    if upload.extension == ".pdf":
        parsed = parse_pdf(upload.data)
    else:
        parsed = parse_docx(upload.data)

    normalized_text = normalize_resume_text(parsed.raw_text)
    sections, section_warnings = detect_sections(normalized_text, parsed.segments)
    all_warnings = [*parsed.warnings, *section_warnings]

    status: ProcessingStatus = "completed_with_warnings" if all_warnings else "completed"
    return ProcessedResume(
        processing_status=status,
        extraction_method=parsed.extraction_method,
        parser_version=parsed.parser_version,
        raw_text=parsed.raw_text,
        normalized_text=normalized_text,
        detected_sections=sections,
        metadata=parsed.metadata,
        warnings=all_warnings,
    )
