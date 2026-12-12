from dataclasses import dataclass

import pymupdf

from app.schemas.resume import ExtractionMetadata, ExtractionWarning
from app.services.section_detector import SourceSegment

MAX_PDF_PAGES = 30
PDF_PARSER_VERSION = "m3-pymupdf-1.0"


class DocumentParseError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class ParsedDocument:
    extraction_method: str
    parser_version: str
    raw_text: str
    segments: list[SourceSegment]
    metadata: ExtractionMetadata
    warnings: list[ExtractionWarning]


def parse_pdf(data: bytes) -> ParsedDocument:
    if not data.lstrip()[:5].startswith(b"%PDF-"):
        raise DocumentParseError(
            "invalid_pdf_structure",
            "The uploaded file does not have a valid PDF header.",
        )

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise DocumentParseError(
            "corrupted_document",
            "The PDF file is corrupted or unreadable.",
        ) from None

    try:
        if doc.needs_pass:
            raise DocumentParseError(
                "password_protected_pdf",
                "Password-protected PDFs cannot be processed. Please upload an unlocked PDF.",
            )

        page_count = len(doc)
        if page_count == 0:
            raise DocumentParseError(
                "empty_document",
                "The PDF contains no pages.",
            )

        warnings: list[ExtractionWarning] = []
        if page_count > MAX_PDF_PAGES:
            warnings.append(
                ExtractionWarning(
                    code="page_limit_truncated",
                    message=(
                        f"PDF has {page_count} pages; processing was bounded to the first "
                        f"{MAX_PDF_PAGES} pages."
                    ),
                )
            )

        pages_to_read = min(page_count, MAX_PDF_PAGES)
        page_texts: list[str] = []
        segments: list[SourceSegment] = []
        empty_pages: list[int] = []
        has_images = False

        for idx in range(pages_to_read):
            page_num = idx + 1
            page = doc[idx]
            if page.get_images(full=False):
                has_images = True

            # Block extraction sorted in reading order (y0, x0).
            blocks = page.get_text("blocks", sort=True)
            text_blocks = [
                str(block[4]).strip()
                for block in blocks
                if len(block) >= 7 and block[6] == 0 and str(block[4]).strip()
            ]
            page_body = "\n".join(text_blocks).strip()
            if not page_body:
                empty_pages.append(page_num)
                warnings.append(
                    ExtractionWarning(
                        code="empty_pdf_page",
                        message=f"Page {page_num} contains no extractable text.",
                        page=page_num,
                    )
                )
            else:
                page_texts.append(page_body)
                segments.append(SourceSegment(text=page_body, page=page_num))

        raw_text = "\n\n".join(page_texts).strip()
        is_image_only = len(raw_text) == 0

        if is_image_only:
            warnings.append(
                ExtractionWarning(
                    code="image_only_pdf",
                    message=(
                        "No selectable text was found in this PDF"
                        + (" (images detected)." if has_images else ".")
                        + " Scanned or image-only PDFs require OCR, which is not enabled yet. "
                        "Please upload a text-based PDF or DOCX resume."
                    ),
                )
            )

        words = raw_text.split() if raw_text else []
        metadata = ExtractionMetadata(
            page_count=page_count,
            empty_pages=empty_pages,
            char_count=len(raw_text),
            word_count=len(words),
            is_image_only=is_image_only,
        )
        return ParsedDocument(
            extraction_method="pymupdf",
            parser_version=PDF_PARSER_VERSION,
            raw_text=raw_text,
            segments=segments,
            metadata=metadata,
            warnings=warnings,
        )
    finally:
        doc.close()
