import re
from dataclasses import dataclass

from app.ai.exceptions import ai_input_too_large
from app.schemas.resume import DetectedSection

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{4}(?!\d)"
)
_EMPLOYMENT_YEARS_RE = re.compile(
    r"^[^|\r\n]+\|[^|\r\n]+\|[ \t]*((?:19|20)\d{2}[ \t]*[-–—][ \t]*(?:19|20)\d{2})[ \t]*\r?$",
    re.MULTILINE,
)
_CONTACT_LABEL_RE = re.compile(
    r"\b(?:phone|telephone|tel|mobile|contact|fax)\s*[:|]", re.IGNORECASE
)


@dataclass(frozen=True)
class PreparedResumeInput:
    prompt_text: str
    grounding_corpus: str
    valid_section_ids: set[str]


def _scrub_contact_pii(text: str, *, preserve_employment_years: bool = False) -> str:
    scrubbed = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    if not preserve_employment_years:
        return _PHONE_RE.sub("[PHONE_REDACTED]", scrubbed)

    # A trailing year range in a role | employer | dates line can resemble a phone number.
    employment_years = {
        match.span(1)
        for match in _EMPLOYMENT_YEARS_RE.finditer(scrubbed)
        if not _CONTACT_LABEL_RE.search(match.group(0))
    }
    return _PHONE_RE.sub(
        lambda match: match.group(0) if match.span() in employment_years else "[PHONE_REDACTED]",
        scrubbed,
    )


def prepare_resume_for_ai(
    *,
    normalized_text: str,
    detected_sections: list[dict],
    max_input_chars: int,
) -> PreparedResumeInput:
    """Prepare privacy-filtered, section-tagged resume content for external AI extraction."""
    blocks: list[str] = []
    grounding_parts: list[str] = []
    valid_section_ids: set[str] = set()

    if detected_sections:
        for idx, raw_sec in enumerate(detected_sections):
            sec = DetectedSection.model_validate(raw_sec)
            section_id = f"section_{idx}"
            if sec.section_type == "contact_information":
                # Exclude personal contact section from external AI transmission.
                continue

            cleaned_content = _scrub_contact_pii(
                sec.content,
                preserve_employment_years=sec.section_type in {"work_experience", "internships"},
            ).strip()
            if not cleaned_content:
                continue

            valid_section_ids.add(section_id)
            meta_parts = [f"id={section_id}", f"type={sec.section_type}"]
            if sec.heading:
                meta_parts.append(f"heading={sec.heading}")
            if sec.page_start is not None:
                meta_parts.append(f"page={sec.page_start}")
            if sec.paragraph_start is not None:
                meta_parts.append(f"paragraph={sec.paragraph_start}")

            blocks.append(f"[{' | '.join(meta_parts)}]\n{cleaned_content}")
            grounding_parts.append(cleaned_content)
    else:
        cleaned = _scrub_contact_pii(normalized_text).strip()
        if cleaned:
            valid_section_ids.add("section_0")
            blocks.append(f"[id=section_0 | type=unclassified]\n{cleaned}")
            grounding_parts.append(cleaned)

    prompt_text = "\n\n".join(blocks).strip()
    if not prompt_text:
        # Fallback if a resume only had contact_information.
        fallback = _scrub_contact_pii(normalized_text).strip()
        prompt_text = f"[id=section_0 | type=unclassified]\n{fallback}"
        valid_section_ids.add("section_0")
        grounding_parts.append(fallback)

    if len(prompt_text) > max_input_chars:
        raise ai_input_too_large(max_input_chars)

    return PreparedResumeInput(
        prompt_text=prompt_text,
        grounding_corpus="\n".join(grounding_parts),
        valid_section_ids=valid_section_ids,
    )
