import re
from dataclasses import dataclass

from app.schemas.resume import DetectedSection, ExtractionWarning, SectionType


@dataclass(frozen=True)
class SourceSegment:
    text: str
    page: int | None = None
    paragraph_index: int | None = None


_HEADING_PATTERNS: tuple[tuple[SectionType, tuple[str, ...]], ...] = (
    (
        "contact_information",
        ("contact", "contact information", "contact details", "personal details", "personal info"),
    ),
    (
        "professional_summary",
        ("summary", "professional summary", "profile", "executive summary", "about me"),
    ),
    ("career_objective", ("objective", "career objective", "career goal")),
    (
        "technical_skills",
        (
            "skills",
            "technical skills",
            "core competencies",
            "technologies",
            "tech stack",
            "tools and technologies",
        ),
    ),
    ("soft_skills", ("soft skills", "interpersonal skills", "leadership skills")),
    (
        "education",
        ("education", "academic background", "academic qualifications", "qualifications"),
    ),
    (
        "work_experience",
        (
            "experience",
            "work experience",
            "professional experience",
            "employment history",
            "career history",
        ),
    ),
    ("internships", ("internships", "internship experience", "industrial training")),
    ("projects", ("projects", "key projects", "academic projects", "personal projects")),
    (
        "certifications",
        ("certifications", "licenses and certifications", "certificates", "credentials"),
    ),
    ("achievements", ("achievements", "honors and awards", "awards", "accomplishments")),
    ("publications", ("publications", "research publications", "papers")),
    ("languages", ("languages", "spoken languages")),
    ("interests", ("interests", "hobbies", "extracurricular activities")),
    (
        "additional_information",
        ("additional information", "other information", "volunteering", "activities"),
    ),
)

_CLEAN_HEADING_RE = re.compile(r"[^a-z0-9\s&/]")


def _match_heading(line: str) -> tuple[SectionType, float] | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 65 or stripped.startswith("- "):
        return None
    # Headings rarely end with sentence punctuation or contain email/URLs.
    if stripped.endswith((".", ",", ";")) or "@" in stripped or "http" in stripped.lower():
        return None

    candidate = _CLEAN_HEADING_RE.sub("", stripped.lower().rstrip(":")).strip()
    candidate = re.sub(r"\s+", " ", candidate)
    if not candidate:
        return None

    for section_type, aliases in _HEADING_PATTERNS:
        if candidate in aliases:
            return section_type, 0.95
        for alias in aliases:
            if candidate.startswith(alias) and len(candidate) <= len(alias) + 12:
                return section_type, 0.78
    return None


def detect_sections(
    normalized_text: str,
    segments: list[SourceSegment] | None = None,
) -> tuple[list[DetectedSection], list[ExtractionWarning]]:
    """Deterministically group normalized resume text into canonical sections."""
    if not normalized_text.strip():
        return [], []

    lines = normalized_text.split("\n")
    warnings: list[ExtractionWarning] = []
    sections: list[DetectedSection] = []

    # Map each line index to optional page/paragraph metadata from source segments.
    line_pages: list[int | None] = []
    line_paras: list[int | None] = []
    if segments:
        for seg in segments:
            seg_lines = [ln for ln in seg.text.split("\n") if ln.strip()]
            for _ in seg_lines:
                line_pages.append(seg.page)
                line_paras.append(seg.paragraph_index)

    non_empty_lines: list[tuple[int, str, int, int]] = []
    cursor = 0
    for idx, line in enumerate(lines):
        start = cursor
        end = start + len(line)
        cursor = end + 1  # account for '\n'
        if line.strip():
            non_empty_lines.append((idx, line, start, end))

    current_type: SectionType = "contact_information"
    current_heading: str | None = None
    current_confidence = 0.6
    current_lines: list[str] = []
    current_char_start = 0
    current_char_end = 0
    current_pages: list[int] = []
    current_paras: list[int] = []

    def flush_section() -> None:
        nonlocal current_lines
        content = "\n".join(current_lines).strip()
        if not content:
            current_lines = []
            return
        sections.append(
            DetectedSection(
                section_type=current_type,
                heading=current_heading,
                content=content,
                page_start=min(current_pages) if current_pages else None,
                page_end=max(current_pages) if current_pages else None,
                paragraph_start=min(current_paras) if current_paras else None,
                paragraph_end=max(current_paras) if current_paras else None,
                char_start=current_char_start,
                char_end=current_char_end,
                confidence=current_confidence,
            )
        )
        current_lines = []

    saw_explicit_heading = False
    for order_idx, (_line_idx, line, start, end) in enumerate(non_empty_lines):
        page = line_pages[order_idx] if order_idx < len(line_pages) else None
        para = line_paras[order_idx] if order_idx < len(line_paras) else None

        matched = _match_heading(line)
        if matched is not None:
            flush_section()
            saw_explicit_heading = True
            current_type, current_confidence = matched
            current_heading = line.strip().rstrip(":")
            current_char_start = start
            current_char_end = end
            current_pages = [page] if page is not None else []
            current_paras = [para] if para is not None else []
            if current_confidence < 0.85:
                warnings.append(
                    ExtractionWarning(
                        code="uncertain_section_heading",
                        message=(
                            f"Section heading '{current_heading}' matched with moderate confidence."
                        ),
                        page=page,
                    )
                )
            continue

        if not current_lines and current_heading is None:
            current_char_start = start
            if not saw_explicit_heading and order_idx > 0:
                current_type = "unclassified"
                current_confidence = 0.4
        current_lines.append(line)
        current_char_end = end
        if page is not None:
            current_pages.append(page)
        if para is not None:
            current_paras.append(para)

    flush_section()

    if not saw_explicit_heading and sections:
        sections[0] = sections[0].model_copy(
            update={"section_type": "unclassified", "confidence": 0.4}
        )
        warnings.append(
            ExtractionWarning(
                code="no_section_headings_detected",
                message=(
                    "No standard resume section headings were detected; "
                    "content preserved as unclassified."
                ),
            )
        )

    return sections, warnings
