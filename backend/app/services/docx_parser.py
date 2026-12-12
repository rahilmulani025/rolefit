import io
import zipfile

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.schemas.resume import ExtractionMetadata, ExtractionWarning
from app.services.pdf_parser import DocumentParseError, ParsedDocument
from app.services.section_detector import SourceSegment

MAX_DOCX_ENTRIES = 500
MAX_DOCX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024  # 25 MB archive expansion guard
DOCX_PARSER_VERSION = "m3-python-docx-1.0"


def _validate_docx_archive(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise DocumentParseError(
                    "unsafe_archive",
                    "The DOCX archive contains too many entries to process safely.",
                )
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise DocumentParseError(
                    "unsafe_archive",
                    "The DOCX archive exceeds the safe uncompressed size limit.",
                )
            names = {info.filename for info in infos}
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise DocumentParseError(
                    "corrupted_document",
                    "The uploaded file is not a valid Word (.docx) document.",
                )
    except DocumentParseError:
        raise
    except (zipfile.BadZipFile, OSError, ValueError):
        raise DocumentParseError(
            "corrupted_document",
            "The DOCX file is corrupted or unreadable.",
        ) from None


def _is_list_paragraph(paragraph: Paragraph) -> bool:
    p_pr = paragraph._p.pPr
    return p_pr is not None and p_pr.find(qn("w:numPr")) is not None


def parse_docx(data: bytes) -> ParsedDocument:
    _validate_docx_archive(data)

    try:
        doc = Document(io.BytesIO(data))
    except Exception:
        raise DocumentParseError(
            "corrupted_document",
            "The DOCX file could not be opened.",
        ) from None

    segments: list[SourceSegment] = []
    raw_chunks: list[str] = []
    paragraph_count = 0
    table_count = 0
    para_idx = 0

    for child in doc.element.body:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = Paragraph(child, doc)
            text = paragraph.text.strip()
            if text:
                paragraph_count += 1
                if _is_list_paragraph(paragraph) and not text.startswith(("-", "*", "•")):
                    text = f"- {text}"
                raw_chunks.append(text)
                segments.append(SourceSegment(text=text, paragraph_index=para_idx))
                para_idx += 1
        elif tag == "tbl":
            table = Table(child, doc)
            table_count += 1
            for row in table.rows:
                row_cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                non_empty_cells = [c for c in row_cells if c]
                if non_empty_cells:
                    row_text = " | ".join(non_empty_cells)
                    raw_chunks.append(row_text)
                    segments.append(SourceSegment(text=row_text, paragraph_index=para_idx))
                    para_idx += 1

    raw_text = "\n".join(raw_chunks).strip()
    warnings: list[ExtractionWarning] = []
    if not raw_text:
        raise DocumentParseError(
            "empty_document",
            "The DOCX document contains no readable text.",
        )

    metadata = ExtractionMetadata(
        paragraph_count=paragraph_count,
        table_count=table_count,
        char_count=len(raw_text),
        word_count=len(raw_text.split()),
        is_image_only=False,
    )
    return ParsedDocument(
        extraction_method="python_docx",
        parser_version=DOCX_PARSER_VERSION,
        raw_text=raw_text,
        segments=segments,
        metadata=metadata,
        warnings=warnings,
    )
