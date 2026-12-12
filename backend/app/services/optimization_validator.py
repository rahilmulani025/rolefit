import json
import re
from dataclasses import dataclass, field

from app.ai.schemas.candidate_profile import CandidateProfileData
from app.ai.schemas.optimization import (
    DEFAULT_SECTION_ORDER,
    OptimizationRecommendationDraft,
    ResumeDocumentData,
    ValidationStatus,
)
from app.services.skill_normalizer import SKILL_ALIASES, normalize_skill_token, term_in_text

_WS_RE = re.compile(r"\s+")
_METRIC_RE = re.compile(
    r"(?:\$|€|£)?\b\d+(?:[.,]\d+)?(?:\s*%|\s*x\b|\s*\+|\s*(?:k|m|b|ms|sec|s|hrs?|hours?|days?|users?|customers?|requests?|rps|qps|engineers?|developers?|members?)\b)?",
    flags=re.IGNORECASE,
)

_UNSUPPORTED_SCALE_PHRASES = (
    "led a team",
    "managed a team",
    "spearheaded",
    "millions of users",
    "billions of",
    "100% uptime",
    "enterprise-wide",
    "expert in",
)

_ALLOWED_SECTIONS = set(DEFAULT_SECTION_ORDER) | {"section_order"}


@dataclass
class ValidatedRecommendation:
    draft: OptimizationRecommendationDraft
    validation_status: ValidationStatus
    validation_warnings: list[str] = field(default_factory=list)
    valid_requirement_ids: list[str] = field(default_factory=list)
    valid_evidence_count: int = 0


def _normalize_ws(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def _collect_valid_entry_ids(doc: ResumeDocumentData) -> dict[str, set[str]]:
    return {
        "technical_skills": {item.id for item in doc.technical_skills},
        "soft_skills": {item.id for item in doc.soft_skills},
        "education": {item.id for item in doc.education},
        "work_experience": {item.id for item in doc.work_experience},
        "internships": {item.id for item in doc.internships},
        "projects": {item.id for item in doc.projects},
        "certifications": {item.id for item in doc.certifications},
        "achievements": {item.id for item in doc.achievements},
        "publications": {item.id for item in doc.publications},
        "languages": {item.id for item in doc.languages},
        "additional_sections": {item.id for item in doc.additional_sections},
    }


def _collect_supported_skills(
    profile: CandidateProfileData,
    doc: ResumeDocumentData,
    normalized_resume_text: str,
) -> set[str]:
    supported: set[str] = set()
    for skill in profile.technical_skills:
        supported.add(normalize_skill_token(skill.name))
    for skill in doc.technical_skills:
        supported.add(normalize_skill_token(skill.name))
    for exp in [*profile.work_experience, *profile.internships]:
        for tech in exp.technologies:
            supported.add(normalize_skill_token(tech))
    for proj in profile.projects:
        for tech in proj.technologies:
            supported.add(normalize_skill_token(tech))
    for alias, canon in SKILL_ALIASES.items():
        if term_in_text(alias, normalized_resume_text):
            supported.add(canon)
    return {s for s in supported if s}


def _extract_numeric_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in _METRIC_RE.finditer(text):
        raw = _normalize_ws(match.group(0))
        if raw:
            tokens.add(raw)
    return tokens


def _extract_bare_numbers(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:[.,]\d+)?\b", text))


def validate_recommendations_batch(
    *,
    drafts: list[OptimizationRecommendationDraft],
    baseline_document: ResumeDocumentData,
    profile: CandidateProfileData,
    normalized_resume_text: str,
    requirement_ids: set[str],
) -> list[ValidatedRecommendation]:
    entry_ids_by_section = _collect_valid_entry_ids(baseline_document)
    supported_skills = _collect_supported_skills(profile, baseline_document, normalized_resume_text)
    profile_blob = json.dumps(profile.model_dump(mode="json"), ensure_ascii=False)
    combined_source_norm = _normalize_ws(f"{normalized_resume_text}\n{profile_blob}")
    combined_source_raw = f"{normalized_resume_text}\n{profile_blob}"
    source_bare_numbers = _extract_bare_numbers(combined_source_raw)

    results: list[ValidatedRecommendation] = []
    for draft in drafts:
        warnings: list[str] = []
        status: ValidationStatus = "valid"

        # 1. Target section check
        if draft.target_section_id not in _ALLOWED_SECTIONS:
            warnings.append(
                f"Target section '{draft.target_section_id}' is not a valid document section."
            )
            status = "rejected_unsupported"

        # 2. Target entry check for entry-level sections
        if (
            draft.target_entry_id
            and draft.target_section_id in entry_ids_by_section
            and draft.target_entry_id not in entry_ids_by_section[draft.target_section_id]
        ):
            warnings.append(
                f"Target entry '{draft.target_entry_id}' was not found in "
                f"'{draft.target_section_id}'."
            )
            if draft.operation_type not in (
                "add_supported_entry",
                "advisory_only",
                "request_clarification",
            ):
                status = "rejected_unsupported"

        # 3. Job requirement ID grounding
        valid_req_ids = [rid for rid in draft.job_requirement_references if rid in requirement_ids]
        dropped_reqs = set(draft.job_requirement_references) - set(valid_req_ids)
        if dropped_reqs:
            warnings.append(
                f"Removed unverified job requirement references: {', '.join(sorted(dropped_reqs))}."
            )

        # 4. Candidate evidence excerpt grounding
        valid_ev_count = 0
        for ev in draft.candidate_evidence_references:
            if _normalize_ws(ev.source_excerpt) in combined_source_norm:
                valid_ev_count += 1
        if (
            draft.operation_type
            not in ("advisory_only", "request_clarification", "reorder_section", "reorder_entries")
            and draft.candidate_evidence_references
            and valid_ev_count == 0
        ):
            warnings.append(
                "Provided candidate evidence excerpts could not be verified verbatim "
                "against source data."
            )
            if status == "valid":
                status = "needs_clarification"

        # 5. Advisory vs resume-mutating operations
        if draft.operation_type == "advisory_only" or draft.category == "skill_development":
            results.append(
                ValidatedRecommendation(
                    draft=draft,
                    validation_status="valid" if status != "rejected_unsupported" else status,
                    validation_warnings=warnings,
                    valid_requirement_ids=valid_req_ids,
                    valid_evidence_count=valid_ev_count,
                )
            )
            continue

        if (
            draft.operation_type == "request_clarification"
            or draft.category == "clarification_required"
        ):
            results.append(
                ValidatedRecommendation(
                    draft=draft,
                    validation_status="needs_clarification"
                    if status != "rejected_unsupported"
                    else status,
                    validation_warnings=warnings,
                    valid_requirement_ids=valid_req_ids,
                    valid_evidence_count=valid_ev_count,
                )
            )
            continue

        # 6. Factual checks on resume-mutating suggestions
        suggested = draft.suggested_content
        original = draft.original_content or ""

        # 6a. Invented numbers / percentages / quantities
        suggested_nums = _extract_bare_numbers(suggested)
        original_nums = _extract_bare_numbers(original)
        new_ungrounded_nums = sorted(suggested_nums - original_nums - source_bare_numbers)
        if new_ungrounded_nums:
            warnings.append(
                "Suggested wording introduces unverified numeric values or metrics "
                f"({', '.join(new_ungrounded_nums[:5])}) not found in source evidence."
            )
            status = "rejected_unsupported"

        # 6b. Invented technical skills
        invented_skills: list[str] = []
        for alias, canon in SKILL_ALIASES.items():
            if term_in_text(alias, suggested) and canon not in supported_skills:
                if not term_in_text(alias, original):
                    invented_skills.append(alias)
        if invented_skills:
            deduped = sorted(set(invented_skills))
            warnings.append(
                "Suggested wording introduces technologies not supported by candidate evidence: "
                f"{', '.join(deduped[:5])}."
            )
            status = "rejected_unsupported"

        # 6c. Unsupported leadership / scale / expertise claims
        suggested_lower = suggested.lower()
        original_lower = original.lower()
        for phrase in _UNSUPPORTED_SCALE_PHRASES:
            if (
                phrase in suggested_lower
                and phrase not in original_lower
                and phrase not in combined_source_norm
            ):
                warnings.append(
                    f"Suggested wording introduces an unverified claim ('{phrase}') "
                    "not present in source evidence."
                )
                if status == "valid":
                    status = "needs_clarification"

        results.append(
            ValidatedRecommendation(
                draft=draft,
                validation_status=status,
                validation_warnings=warnings,
                valid_requirement_ids=valid_req_ids,
                valid_evidence_count=valid_ev_count,
            )
        )

    return results
