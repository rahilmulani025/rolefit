from app.ai.schemas.job_analysis import SCORING_VERSION
from app.services.documents.document_validator import ParsedGeneratedDocument
from app.services.documents.schemas import OutputFormat, ReadabilityCheckItem, ReadabilityReport
from app.services.scoring_engine import score_ats_readability


def assess_generated_document_readability(
    *,
    parsed_doc: ParsedGeneratedDocument,
    output_format: OutputFormat,
) -> ReadabilityReport:
    score, meta = score_ats_readability(
        normalized_text=parsed_doc.normalized_text,
        detected_sections=[s.model_dump(mode="json") for s in parsed_doc.detected_sections],
        extraction_metadata=parsed_doc.metadata.model_dump(mode="json"),
        extraction_warnings=[w.model_dump(mode="json") for w in parsed_doc.extraction_warnings],
    )
    checks = [
        ReadabilityCheckItem(
            check=str(item["check"]),
            passed=bool(item["passed"]),
            points=int(item["points"]),
        )
        for item in meta.get("checks", [])
    ]
    recognized = [
        s.heading or s.section_type.replace("_", " ").title()
        for s in parsed_doc.detected_sections
        if s.section_type != "unclassified"
    ]
    limitations: list[str] = [
        "Automated readability checks evaluate text extractability and heading structure, "
        "not visual aesthetics.",
    ]
    if output_format == "docx":
        limitations.append(
            "DOCX page count cannot be measured reliably without a desktop "
            "Word/LibreOffice layout engine."
        )

    return ReadabilityReport(
        output_format=output_format,
        scoring_version=SCORING_VERSION,
        ats_readability_score=score,
        machine_readable_text=not parsed_doc.metadata.is_image_only
        and parsed_doc.metadata.char_count > 0,
        recognized_headings=list(dict.fromkeys(recognized)),
        content_preservation_passed=parsed_doc.validation.valid,
        page_count=parsed_doc.validation.page_count,
        checks=checks,
        warnings=list(parsed_doc.validation.warnings),
        limitations=limitations,
    )
