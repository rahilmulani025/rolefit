import re
from dataclasses import dataclass

import fitz

from app.schemas.resume import DetectedSection, ExtractionMetadata, ExtractionWarning
from app.services.documents.document_layout import PreparedResumeLayout
from app.services.documents.schemas import DocumentValidationResult, OutputFormat
from app.services.docx_parser import parse_docx
from app.services.pdf_parser import parse_pdf
from app.services.section_detector import detect_sections
from app.services.text_normalizer import normalize_resume_text

_WS_RE = re.compile(r"\s+")


@dataclass
class ParsedGeneratedDocument:
    validation: DocumentValidationResult
    normalized_text: str
    detected_sections: list[DetectedSection]
    metadata: ExtractionMetadata
    extraction_warnings: list[ExtractionWarning]


def _collapse(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def validate_generated_document(
    *,
    data: bytes,
    output_format: OutputFormat,
    layout: PreparedResumeLayout,
    initial_warnings: list[str] | None = None,
) -> ParsedGeneratedDocument:
    errors: list[str] = []
    warnings: list[str] = list(initial_warnings or [])
    page_count: int | None = None

    if not data:
        errors.append("Generated document is empty.")
        return ParsedGeneratedDocument(
            validation=DocumentValidationResult(valid=False, errors=errors, warnings=warnings),
            normalized_text="",
            detected_sections=[],
            metadata=ExtractionMetadata(char_count=0, word_count=0, is_image_only=True),
            extraction_warnings=[],
        )

    if output_format == "pdf":
        if not data.startswith(b"%PDF-"):
            errors.append("Generated PDF lacks a valid %PDF- signature.")
        try:
            with fitz.open(stream=data, filetype="pdf") as pdf_doc:
                page_count = pdf_doc.page_count
                for idx, page in enumerate(pdf_doc, start=1):
                    rect = page.rect
                    blocks = page.get_text("blocks")
                    if not page.get_text("text").strip():
                        warnings.append(f"Generated PDF page {idx} contains no extractable text.")
                    for blk in blocks:
                        x0, y0, x1, y1, blk_text = blk[:5]
                        if str(blk_text).strip():
                            if x0 < -2 or y0 < -2 or x1 > rect.width + 2 or y1 > rect.height + 2:
                                warnings.append(
                                    f"Page {idx} has text block near or outside page bounds."
                                )
                            if "\ufffd" in str(blk_text):
                                warnings.append(
                                    f"Page {idx} contains Unicode replacement characters."
                                )
            parsed = parse_pdf(data)
        except Exception as exc:
            errors.append(f"Generated PDF could not be parsed by PyMuPDF: {exc}")
            return ParsedGeneratedDocument(
                validation=DocumentValidationResult(
                    valid=False, errors=errors, warnings=warnings, page_count=page_count
                ),
                normalized_text="",
                detected_sections=[],
                metadata=ExtractionMetadata(char_count=0, word_count=0, is_image_only=True),
                extraction_warnings=[],
            )
    else:
        if not data.startswith(b"PK"):
            errors.append("Generated DOCX lacks a valid ZIP/PK package signature.")
        try:
            parsed = parse_docx(data)
        except Exception as exc:
            errors.append(f"Generated DOCX could not be parsed: {exc}")
            return ParsedGeneratedDocument(
                validation=DocumentValidationResult(valid=False, errors=errors, warnings=warnings),
                normalized_text="",
                detected_sections=[],
                metadata=ExtractionMetadata(char_count=0, word_count=0, is_image_only=False),
                extraction_warnings=[],
            )

    normalized_text = normalize_resume_text(parsed.raw_text)
    detected_sections, section_warnings = detect_sections(normalized_text, parsed.segments)
    warnings.extend(w.message for w in section_warnings)
    collapsed = _collapse(normalized_text)

    if not collapsed:
        errors.append("No readable text could be extracted from the generated document.")

    # Candidate name check
    if layout.candidate_name and _collapse(layout.candidate_name) not in collapsed:
        errors.append(f"Candidate name '{layout.candidate_name}' was not found in extracted text.")

    # Section headings preservation
    preserved_sections: list[str] = []
    missing_terms: list[str] = []
    for sec in layout.sections:
        if _collapse(sec.heading) in collapsed:
            preserved_sections.append(sec.heading)
        else:
            missing_terms.append(sec.heading)

    # Check key technical tokens / entry titles
    for sec in layout.sections:
        for entry in sec.entries:
            if entry.title and _collapse(entry.title) not in collapsed:
                missing_terms.append(entry.title)

    if missing_terms:
        warnings.append(
            "Some expected headings or titles were not matched verbatim in extracted text: "
            + ", ".join(missing_terms[:5])
        )

    # Internal metadata leakage guard
    for forbidden in ("ai_extracted", "optimization_accepted", "candidate_evidence_references"):
        if forbidden in collapsed:
            errors.append(f"Internal metadata token '{forbidden}' leaked into exported document.")

    if page_count is not None and page_count > 1:
        warnings.append(
            f"Generated PDF spans {page_count} pages. If you prefer a 1-page layout, "
            "try reducing section spacing or font size slightly."
        )

    return ParsedGeneratedDocument(
        validation=DocumentValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=list(dict.fromkeys(warnings)),
            extracted_char_count=parsed.metadata.char_count,
            extracted_word_count=parsed.metadata.word_count,
            page_count=page_count,
            preserved_sections=preserved_sections,
            missing_expected_terms=missing_terms[:10],
        ),
        normalized_text=normalized_text,
        detected_sections=detected_sections,
        metadata=parsed.metadata,
        extraction_warnings=parsed.warnings,
    )
